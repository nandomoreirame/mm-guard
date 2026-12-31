"""Client of the mm-guard file channel: $XDG_RUNTIME_DIR/mm-guard/{fill,result}.

The service reads one request file and answers in one result file, and the desktop
window and mm-fill use the same pair. Requests from this process are serialised with a
lock, and an answer that does not belong to the request (the window's status poll wins
the race) is asked for again.
"""

import fcntl
import json
import os
import threading
import time


class ServiceDown(Exception):
    """The channel directory is missing: the service is not running."""


class ServiceTimeout(Exception):
    """The service did not answer in time."""


def default_root():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "mm-guard")


class Channel:
    def __init__(self, root=None, poll=0.05, timeout=15.0, fresh_timeout=150.0, status_ttl=0.5, attempts=3):
        self.root = root or default_root()
        self.poll, self.timeout, self.status_ttl, self.attempts = poll, timeout, status_ttl, attempts
        self.fresh_timeout = fresh_timeout      # the service searches its objects again: it can take minutes
        self._lock = threading.Lock()
        self._cache = (0.0, None)
        self._reloading = False

    def _roundtrip(self, text, timeout=None):
        if not os.path.isdir(self.root):
            raise ServiceDown(self.root)
        req, res = os.path.join(self.root, "fill"), os.path.join(self.root, "result")
        with self._lock, open(os.path.join(self.root, "web.lock"), "w") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX)
            try:
                os.remove(res)
            except OSError:
                pass
            tmp = req + ".web.tmp"
            with open(tmp, "w") as f:
                f.write(text)
            os.replace(tmp, req)
            end = time.monotonic() + (timeout or self.timeout)
            while time.monotonic() < end:
                if os.path.exists(res):
                    time.sleep(self.poll)
                    out = self._read(res)
                    if out is not None:
                        return out
                time.sleep(self.poll)
            try:
                os.remove(req)
            except OSError:
                pass
            raise ServiceTimeout(text)

    @staticmethod
    def _read(path):
        """The answer file's text, or None when it is gone: the window and mm-fill remove the
        result before each request of theirs, so it can vanish between looking and reading."""
        try:
            with open(path) as f:
                return f.read()
        except FileNotFoundError:
            return None

    def command(self, text):
        """Send a validated command line and return the service's answer."""
        for _ in range(self.attempts):
            out = self._roundtrip(text)
            if not out.lstrip().startswith("{"):
                return out
        raise ServiceTimeout("the channel kept answering another request")

    def status(self, fresh=False):
        """The parsed status JSON, cached for a moment so several phones do not flood it.

        fresh=True skips the cache and asks the service to look for its objects again
        (`status=fresh`, read-only), which is what the Reload button does. That search is
        slow, so a normal status asked meanwhile gets the last known answer at once."""
        at, value = self._cache
        if not fresh and value is not None and (self._reloading or time.monotonic() - at < self.status_ttl):
            return value
        if fresh:
            self._reloading = True
        try:
            for _ in range(self.attempts):
                out = self._roundtrip("status=fresh" if fresh else "status", self.fresh_timeout if fresh else None)
                try:
                    value = json.loads(out)
                except ValueError:
                    continue
                self._cache = (time.monotonic(), value)
                return value
        finally:
            if fresh:
                self._reloading = False
        raise ServiceTimeout("no status answer")
