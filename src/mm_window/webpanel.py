"""The phone panel: the web server as a child process of the window, plus its QR code.

The service keeps no network listener. The window starts `mm-window --web` as a normal user
process when the user asks, shows the address it prints, and stops it again. The child dies
with the window.
"""

import os
import re
import signal
import subprocess
import sys
import threading

_LISTENING = re.compile(r"^mm-web listening on (http://\S+)$")
_PDEATHSIG = 1      # PR_SET_PDEATHSIG


def child_argv(frozen=None, executable=None, script=None):
    """The command that runs the web server: this program again, with --web."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    executable = executable or sys.executable
    if frozen:
        return [executable, "--web"]
    script = script or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mm-window.py")
    return [executable, os.path.normpath(script), "--web"]


def parse_url(line):
    """The address in the server's `listening on` line, or None for any other line."""
    match = _LISTENING.match(line.strip())
    return match.group(1) if match else None


def qr_png(url, run=subprocess.run):
    """PNG bytes of the QR code of url made by `qrencode`, or None when it cannot be made.

    The address goes in on stdin, never on the command line or in a file.
    """
    if not url:
        return None
    try:
        done = run(["qrencode", "-t", "PNG", "-o", "-", "-s", "6", "-m", "2", "-l", "M"],
                   input=url.encode(), capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 and done.stdout else None


def _die_with_parent():
    """Make the kernel stop the child when the window process ends, even on a crash."""
    try:
        import ctypes
        ctypes.CDLL(None).prctl(_PDEATHSIG, signal.SIGTERM)
    except (OSError, AttributeError):
        pass


class WebPanel:
    """Start and stop the web server child; `state` is off, starting, on or error."""

    def __init__(self, popen=subprocess.Popen, on_change=None, argv=None, stop_wait=3.0):
        self._popen = popen
        self._on_change = on_change or (lambda: None)
        self._argv = argv
        self._stop_wait = stop_wait
        self._lock = threading.Lock()
        self._proc = None
        self._thread = None
        self.state = "off"
        self.url = None
        self.message = ""

    def start(self):
        """Launch the server; a second call while it runs does nothing."""
        with self._lock:
            if self._proc is not None:
                return
            argv = self._argv or child_argv()
            try:
                proc = self._popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, text=True, bufsize=1,
                                   preexec_fn=_die_with_parent)
            except OSError as exc:
                self._set("error", None, str(exc))
                return
            self._proc = proc
            self._set("starting", None, "")
            self._thread = threading.Thread(target=self._read, args=(proc,), daemon=True)
            self._thread.start()

    def stop(self):
        """Stop the server and wait for it; kill it when it ignores the request."""
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=self._stop_wait)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=self._stop_wait)
        self._set("off", None, "")

    def join(self, timeout=None):
        """Wait for the output reader to end (tests)."""
        if self._thread is not None:
            self._thread.join(timeout)

    def _read(self, proc):
        last = ""
        for line in proc.stdout:        # keep draining: a full pipe would block the server
            line = line.strip()
            url = parse_url(line)
            if url:
                with self._lock:
                    if self._proc is proc:
                        self._set("on", url, "")
            elif line and self.state != "on":
                last = line
        try:
            code = proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            return                  # closed its output but still runs: leave the state alone
        with self._lock:
            if self._proc is not proc:
                return              # stop() already handled it
            self._proc = None
            if self.state == "on" or code == 0:
                self._set("off", None, "")
            else:
                self._set("error", None, last or f"exit {code}")

    def _set(self, state, url, message):
        self.state, self.url, self.message = state, url, message
        self._on_change()
