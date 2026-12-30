"""Service client: file channel, status states, one worker, service control."""

import json
import os
import time


class Status:
    """One status answer: service state plus game, modes and values."""

    def __init__(self, state="stopped", game_running=False, pid=None,
                 modes=None, values=None, last_result=None, build=None,
                 supported=None):
        self.build, self.supported = build, supported
        self.state = state
        self.game_running = game_running
        self.pid = pid
        self.modes = modes if modes is not None else {
            "god": False, "jump": False, "fury": False, "harpoon": False, "hidden": [], "auto": []}
        self.values = values if values is not None else {}
        self.last_result = last_result

    @classmethod
    def from_payload(cls, data):
        """Status from a parsed payload (a closed game means no values)."""
        game = data.get("game", {})
        running = bool(game.get("running"))
        return cls(state="active", game_running=running,
                   pid=game.get("pid") if running else None,
                   modes=data.get("modes") or cls().modes,
                   values=dict(data.get("values") or {}) if running else {},
                   last_result=data.get("last_result"),
                   build=game.get("build") if running else None,
                   supported=game.get("supported") if running else None)


class FileTransport:
    """Request channel over $XDG_RUNTIME_DIR/mm-guard files."""

    def __init__(self, root=None):
        self.root = root or os.path.join(
            os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "mm-guard")

    def request(self, text, timeout):
        """Write text atomically and wait for the answer or raise."""
        req = os.path.join(self.root, "fill")
        res = os.path.join(self.root, "result")
        if not os.path.isdir(self.root):
            raise FileNotFoundError(self.root)
        try:
            os.remove(res)
        except OSError:
            pass
        tmp = req + ".tmp"
        with open(tmp, "w") as f:
            f.write(text)
        os.replace(tmp, req)
        end = time.time() + timeout
        while time.time() < end:
            if os.path.exists(res):
                time.sleep(0.05)
                with open(res) as f:
                    return f.read()
            time.sleep(0.05)
        try:
            os.remove(req)
        except OSError:
            pass
        raise TimeoutError(text)


class Client:
    """High-level requests with service-state memory across failures."""

    def __init__(self, transport=None):
        self.transport = transport or FileTransport()
        self._last = Status()
        self._failures = 0

    def request(self, text, timeout=15):
        """Raw answer text for a fill command."""
        return self.transport.request(text, timeout)

    def status(self, fresh=False):
        """Current status; the first miss keeps the old one, the second stops.

        fresh asks the service to scan for objects now (still read-only).
        """
        try:
            raw = self.transport.request("status=fresh" if fresh else "status", 6 if fresh else 2)
        except OSError:
            return self._failed()
        try:
            data = json.loads(raw)
        except ValueError:
            return self._outdated()
        if not isinstance(data, dict) or data.get("service") != "active":
            return self._outdated()
        self._failures = 0
        self._last = Status.from_payload(data)
        return self._last

    def _failed(self):
        self._failures += 1
        if self._failures >= 2:
            self._last = Status(state="stopped")
        return self._last

    def _outdated(self):
        self._failures = 0
        self._last = Status(state="outdated")
        return self._last


from mm_window.control import Runner, ServiceControl
from mm_window.worker import Worker
