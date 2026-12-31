"""Test doubles: fake channel transport and fake systemctl runner."""

import json


class FakeTransport:
    """Channel double: records commands and answers status for its state."""

    def __init__(self, state="active"):
        self.state = state
        self.seen = []
        self.modes = {"god": False, "jump": False, "fury": False, "harpoon": False, "hidden": [], "auto": []}
        self.values = {"health": {"value": 800.0, "max": 1000.0},
                       "nitro": {"value": 3.0, "max": 4.0},
                       "car": {"value": 60.0, "max": 100.0},
                       "scrap": {"value": 51.0, "max": 999999.0},
                       "ammo": {"rifle": {"value": 7, "max": 10},
                                "shotgun": {"value": 4, "max": 10},
                                "thunder": {"value": 0, "max": 3}}}
        self.last_result = None

    def request(self, text, timeout=15):
        """Record text and answer like the service would in this state."""
        if self.state == "stopped":
            raise FileNotFoundError("mm-guard")
        self.seen.append(text)
        if self.state == "outdated":
            return "status: unknown name (use: all)"
        if text in ("status", "status=fresh"):
            payload = {"service": "active",
                       "game": {"running": self.state == "active",
                                "pid": 1234 if self.state == "active" else None,
                                "build": "76814792:5628a448"
                                if self.state == "active" else None,
                                "supported": True
                                if self.state == "active" else None},
                       "modes": dict(self.modes),
                       "values": dict(self.values) if self.state == "active"
                       else {}}
            if self.last_result is not None:
                payload["last_result"] = self.last_result
            return json.dumps(payload)
        self.apply(text)
        self.last_result = f"{text}: ok"
        return self.last_result

    def apply(self, text):
        """Fold a mode command into the next status answer."""
        for token in text.split():
            name, _, value = token.partition("=")
            mode = value.lower()
            if name == "god" and mode in ("on", "off", "1", "0"):
                self.modes["god"] = mode in ("on", "1")
            elif name == "jump" and mode in ("on", "off", "1", "0"):
                self.modes["jump"] = mode in ("on", "1")
            elif name == "harpoon" and mode in ("on", "off", "1", "0"):
                self.modes["harpoon"] = mode in ("on", "1")
            elif name == "fury" and mode in ("on", "off", "1", "0"):
                self.modes["fury"] = mode in ("on", "1")
            elif name == "hide":
                self.modes["hidden"] = [] if mode == "off" else sorted(
                    value.split(","))
            elif name == "auto":
                self.modes["auto"] = [] if mode == "off" else sorted(
                    value.split(","))


class FakeLogReader:
    """Canned journal lines emitted synchronously for smoke tests."""

    def __init__(self, lines):
        self._lines = list(lines)
        self.started = False
        self.stopped = False

    def start(self, callback):
        """Emit every canned line straight into the callback."""
        self.started = True
        for line in self._lines:
            callback(line)

    def stop(self):
        """Mark the reader stopped (nothing runs in the background)."""
        self.stopped = True


class FakeRunner:
    """systemctl double recording every call with scripted exit codes."""

    def __init__(self):
        self.calls = []
        self.codes = {}

    def run(self, argv):
        """Record argv and return the scripted code for its action."""
        self.calls.append(list(argv))
        return self.codes.get(argv[2], 0)


def _pixel_png():
    """A 1x1 PNG: the smoke run needs a picture the toolkit can load, not a real QR code."""
    import struct
    import zlib

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff")) + chunk(b"IEND", b""))


PIXEL_PNG = _pixel_png()


class FakeWebProc:
    """Phone panel child that prints its address and runs until terminated."""

    URL = "http://my-pc.tailnet.ts.net:8787/"

    def __init__(self):
        import io
        self.stdout = io.StringIO(f"mm-web listening on {self.URL}\n")
        self.code = None

    def poll(self):
        return self.code

    def terminate(self):
        self.code = -15

    def kill(self):
        self.code = -9

    def wait(self, timeout=None):
        import subprocess
        if self.code is None:
            raise subprocess.TimeoutExpired("fake", timeout)
        return self.code


def fake_web_popen(argv, **options):
    """Popen double for WebPanel."""
    return FakeWebProc()
