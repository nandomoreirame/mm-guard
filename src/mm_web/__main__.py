"""Run: python -m mm_web [--port N] [--allow-login EMAIL] [--static DIR]"""

import argparse
import os
import sys

from . import tailscale
from .app import make_server
from .channel import Channel


def default_static():
    """The built page: web/dist in a checkout, web/ next to the bundle once packaged."""
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "web")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "dist")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mm-web", description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--bind", default="tailscale",
                        help="'tailscale' (default) or an address; only Tailscale or loopback addresses are accepted")
    parser.add_argument("--static", default=default_static(),
                        help="the built page")
    parser.add_argument("--allow-login", action="append", default=[], metavar="EMAIL",
                        help="only accept this Tailscale user (repeatable); default: any device of the tailnet")
    args = parser.parse_args(argv)

    try:
        bind = tailscale.find_bind_ip() if args.bind == "tailscale" else args.bind
    except tailscale.TailscaleError as exc:
        print(f"mm-web: {exc}", file=sys.stderr)
        return 2
    loopback = tailscale.is_loopback(bind)
    if not (loopback or tailscale.is_tailnet_ip(bind)):
        print(f"mm-web: refusing to listen on {bind}: only a Tailscale or loopback address is allowed",
              file=sys.stderr)
        return 2
    hosts = {bind}
    dns = None if loopback else tailscale.own_dns_name()
    if dns:
        hosts.add(dns)
    if loopback:
        hosts.add("localhost")
    policy = tailscale.PeerPolicy(allow_loopback=loopback, logins=args.allow_login)
    server = make_server(bind, args.port, Channel(), args.static, policy, hosts)
    print(f"mm-web listening on http://{dns or bind}:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
