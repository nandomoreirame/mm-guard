"""The HTTP server: a small JSON API over the channel, plus the built page."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import channel as chan
from . import commands, tailscale

MAX_BODY = 4096
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
        ".png": "image/png", ".ico": "image/x-icon", ".webmanifest": "application/manifest+json",
        ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".map": "application/json"}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


def _host(value):
    """Host name of a Host header or an origin, without the port."""
    value = (value or "").strip().lower()
    if value.startswith("["):
        return value[1:value.find("]")] if "]" in value else ""
    return value.rsplit(":", 1)[0] if value.count(":") == 1 else value


class Handler(BaseHTTPRequestHandler):
    server_version = "mm-web"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    # -- plumbing ---------------------------------------------------------------------------
    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} {self.command} {self.path.split('?')[0]} -> {args[1] if len(args) > 1 else ''}",
              file=sys.stderr, flush=True)

    def _send(self, code, body=b"", ctype="application/json", cache="no-store", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, payload):
        self._send(code, json.dumps(payload).encode() + b"\n")

    def _refuse(self, code, why):
        self._json(code, {"ok": False, "error": why})

    def _allowed(self):
        srv = self.server
        if not srv.policy.permits(self.client_address[0], srv.whois):
            self._refuse(403, "peer-not-allowed")
            return False
        if _host(self.headers.get("Host")) not in srv.allowed_hosts:
            self._refuse(403, "host-not-allowed")
            return False
        origin = self.headers.get("Origin")
        if origin and _host(urlsplit(origin).netloc) not in srv.allowed_hosts:
            self._refuse(403, "origin-not-allowed")
            return False
        return True

    # -- routes -----------------------------------------------------------------------------
    def do_GET(self):
        if not self._allowed():
            return
        path, _, query = self.path.partition("?")
        if path == "/api/health":
            return self._json(200, {"ok": True})
        if path == "/api/status":
            fresh = "fresh=1" in query.split("&")
            return self._call(lambda: self.server.channel.status(fresh=fresh), lambda data: data)
        if path.startswith("/api/"):
            return self._refuse(404, "not-found")
        self._static(path)

    def do_POST(self):
        self.close_connection = True      # a refused body may be left unread: never reuse the connection
        if not self._allowed():
            return
        if self.path.split("?", 1)[0] != "/api/command":
            return self._refuse(404, "not-found")
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._refuse(415, "json-only")
        try:
            size = int(self.headers.get("Content-Length") or "")
        except ValueError:
            return self._refuse(411, "length-required")
        if size < 0 or size > MAX_BODY:
            return self._refuse(413, "too-big")
        try:
            body = json.loads(self.rfile.read(size))
            tokens = commands.validate(body.get("tokens") if isinstance(body, dict) else None)
        except ValueError as exc:
            return self._refuse(400, str(exc) or "bad-request")
        self._call(lambda: self.server.channel.command(commands.to_text(tokens)),
                   lambda out: {"ok": True, "result": out.strip()})

    def _call(self, action, wrap):
        try:
            result = action()
        except chan.ServiceDown:
            return self._refuse(503, "service-down")
        except chan.ServiceTimeout:
            return self._refuse(504, "service-timeout")
        except OSError:
            return self._refuse(503, "channel-error")
        except Exception as exc:                  # never show the user a traceback or an internal detail
            print(f"internal error: {type(exc).__name__}", file=sys.stderr, flush=True)
            return self._refuse(500, "internal-error")
        self._json(200, wrap(result))

    def _method_not_allowed(self):
        if self._allowed():
            self._refuse(405, "method-not-allowed")

    do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _method_not_allowed

    def _static(self, path):
        root = self.server.static_root
        parts = [p for p in unquote(path).split("/") if p]
        if any(p in (".", "..") or "\0" in p or "\\" in p for p in parts):
            return self._refuse(404, "not-found")
        target = root.joinpath(*parts) if parts else root / "index.html"
        try:
            target = target.resolve()
            inside = target.is_relative_to(root)
        except OSError:
            inside = False
        if not inside:
            return self._refuse(404, "not-found")
        if target.is_file():
            kind = target.suffix.lower()
            cache = "public, max-age=31536000, immutable" if parts and parts[0] == "assets" else "no-cache"
            return self._send(200, target.read_bytes(), MIME.get(kind, "application/octet-stream"), cache)
        if parts and "." in parts[-1]:
            return self._refuse(404, "not-found")
        index = root / "index.html"
        if index.is_file():
            return self._send(200, index.read_bytes(), MIME[".html"], "no-cache")
        self._refuse(404, "not-found")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(bind, port, channel, static_dir, policy, allowed_hosts, whois=None):
    """Build the server; `allowed_hosts` are the Host names a client may use."""
    server = Server((bind, port), Handler)
    server.channel = channel
    server.static_root = Path(static_dir).resolve()
    server.policy = policy
    server.allowed_hosts = {h.lower() for h in allowed_hosts}
    server.whois = whois or tailscale.whois_login
    return server
