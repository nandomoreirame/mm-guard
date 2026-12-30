"""One background thread for every channel and systemctl call."""

import threading
from collections import deque


class Worker:
    """One thread for every channel and systemctl call."""

    def __init__(self):
        self._queue = deque()
        self._status_pending = False
        self._current = None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def submit(self, fn, callback, urgent=False, kind="cmd"):
        """Run fn() later, calling callback(result or exception) on this thread."""
        with self._lock:
            if kind == "status" and self._status_pending:
                return False
            if kind == "status":
                self._status_pending = True
            if urgent:
                self._queue.appendleft((fn, callback, kind))
            else:
                self._queue.append((fn, callback, kind))
            self._wake.set()
        return True

    def busy(self):
        """True while a task runs or waits."""
        with self._lock:
            return self._current is not None or bool(self._queue)

    def stop(self):
        """Drop the queue and join the thread."""
        with self._lock:
            self._queue.clear()
            self._status_pending = False
            self._queue.appendleft((None, None, "stop"))
            self._wake.set()
        self._thread.join(timeout=10)

    def _run(self):
        while True:
            self._wake.wait()
            with self._lock:
                if not self._queue:
                    self._wake.clear()
                    continue
                fn, callback, kind = self._queue.popleft()
                if kind == "stop":
                    return
                self._current = kind
            try:
                result = fn()
            except Exception as error:  # callback sees failures as values
                result = error
            with self._lock:
                self._current = None
                if kind == "status":
                    self._status_pending = False
            callback(result)
