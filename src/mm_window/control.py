"""Service state and actions through systemctl."""

import subprocess


class Runner:
    """systemctl runner (inject a fake in tests)."""

    def run(self, argv):
        """Exit code of argv."""
        return subprocess.run(argv, capture_output=True).returncode


class ServiceControl:
    """Service state and actions through systemctl."""

    UNIT = "mm-guard.service"

    def __init__(self, runner=None, worker=None):
        self.runner = runner or Runner()
        self.worker = worker

    def is_active(self):
        """True only when the unit reports active (exit 0)."""
        return self.runner.run(
            ["systemctl", "--user", "is-active", self.UNIT]) == 0

    def restart(self, callback=None):
        """Restart the unit, on the worker when one is set."""
        return self._act("restart", callback)

    def stop(self, callback=None):
        """Stop the unit, on the worker when one is set."""
        return self._act("stop", callback)

    def start(self, callback=None):
        """Start the unit, on the worker when one is set."""
        return self._act("start", callback)

    def _act(self, action, callback):
        argv = ["systemctl", "--user", action, self.UNIT]
        if self.worker is None:
            code = self.runner.run(argv)
            if callback is not None:
                callback(code)
            return code
        self.worker.submit(lambda: self.runner.run(argv),
                           callback or (lambda _code: None), urgent=True)
