"""Checks for the phone panel controller. Run: python3 tests/test_window_webpanel.py"""
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import webpanel


class FakeProc:
    """A child process whose output is a fixed text; it ends when `end` is set."""

    def __init__(self, text, code=None):
        self.stdout = io.StringIO(text)
        self.code = code
        self.terminated = self.killed = False

    def poll(self):
        return self.code

    def terminate(self):
        self.terminated = True
        self.code = -15

    def kill(self):
        self.killed = True
        self.code = -9

    def wait(self, timeout=None):
        if self.code is None:
            raise subprocess.TimeoutExpired("fake", timeout)
        return self.code


def make(proc, **kw):
    seen = []
    argvs = []

    def popen(argv, **options):
        argvs.append((argv, options))
        return proc

    panel = webpanel.WebPanel(popen=popen, on_change=lambda: seen.append(panel.state), **kw)
    return panel, seen, argvs


def settle(panel):
    panel.join(2)


def test_dev_runs_the_window_script_with_web():
    argv = webpanel.child_argv(frozen=False, executable="/usr/bin/python3", script="/x/src/mm-window.py")
    assert argv == ["/usr/bin/python3", "/x/src/mm-window.py", "--web"]


def test_a_packaged_build_runs_itself_with_web():
    argv = webpanel.child_argv(frozen=True, executable="/opt/mm-window/mm-window", script="ignored")
    assert argv == ["/opt/mm-window/mm-window", "--web"]


def test_the_url_comes_from_the_listening_line():
    assert webpanel.parse_url("mm-web listening on http://pc.tail.ts.net:8787/\n") == "http://pc.tail.ts.net:8787/"
    assert webpanel.parse_url("mm-web: cannot run tailscale") is None
    assert webpanel.parse_url("listening on https://evil.example/") is None


def test_starting_shows_the_url_once_the_child_prints_it():
    panel, seen, argvs = make(FakeProc("mm-web listening on http://100.64.0.2:8787/\n"))
    assert panel.state == "off"
    panel.start()
    settle(panel)
    assert panel.url == "http://100.64.0.2:8787/"
    assert "on" in seen
    assert argvs[0][1]["stdout"] == subprocess.PIPE
    assert argvs[0][1]["stderr"] == subprocess.STDOUT


def test_a_child_that_dies_before_the_url_is_an_error_with_its_last_line():
    panel, _seen, _ = make(FakeProc("starting\nmm-web: cannot run tailscale: no\n", code=2))
    panel.start()
    settle(panel)
    assert panel.state == "error"
    assert panel.url is None
    assert panel.message == "mm-web: cannot run tailscale: no"


def test_a_child_that_ends_after_serving_goes_back_to_off():
    panel, _seen, _ = make(FakeProc("mm-web listening on http://100.64.0.2:8787/\n", code=0))
    panel.start()
    settle(panel)
    assert panel.state == "off"
    assert panel.url is None


def test_stop_terminates_the_child_and_clears_the_url():
    proc = FakeProc("mm-web listening on http://100.64.0.2:8787/\n")
    panel, _seen, _ = make(proc)
    panel.start()
    settle(panel)
    panel.stop()
    assert proc.terminated and not proc.killed
    assert panel.state == "off" and panel.url is None


def test_stop_kills_a_child_that_ignores_terminate():
    class Stubborn(FakeProc):
        def terminate(self):
            self.terminated = True

        def wait(self, timeout=None):
            if self.killed:
                return -9
            raise subprocess.TimeoutExpired("fake", timeout)

    proc = Stubborn("mm-web listening on http://100.64.0.2:8787/\n")
    panel, _seen, _ = make(proc, stop_wait=0.01)
    panel.start()
    settle(panel)
    panel.stop()
    assert proc.terminated and proc.killed


def test_a_second_start_does_not_launch_another_child():
    panel, _seen, argvs = make(FakeProc("mm-web listening on http://100.64.0.2:8787/\n"))
    panel.start()
    settle(panel)
    panel.start()
    assert len(argvs) == 1


def test_a_missing_executable_is_an_error():
    def popen(argv, **options):
        raise OSError("no such file")

    panel = webpanel.WebPanel(popen=popen)
    panel.start()
    assert panel.state == "error" and "no such file" in panel.message


def test_qr_png_feeds_the_url_on_stdin_and_returns_the_bytes():
    calls = []

    def run(argv, **kw):
        calls.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, stdout=b"\x89PNG-bytes", stderr=b"")

    data = webpanel.qr_png("http://pc.ts.net:8787/", run=run)
    assert data == b"\x89PNG-bytes"
    argv, kw = calls[0]
    assert argv[0] == "qrencode" and "PNG" in argv and "http://pc.ts.net:8787/" not in argv
    assert kw["input"] == b"http://pc.ts.net:8787/"


def test_qr_png_gives_none_without_qrencode_or_on_failure():
    def missing(argv, **kw):
        raise FileNotFoundError("qrencode")

    def failing(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, stdout=b"", stderr=b"boom")

    assert webpanel.qr_png("http://x/", run=missing) is None
    assert webpanel.qr_png("http://x/", run=failing) is None
    assert webpanel.qr_png("", run=failing) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("WEBPANEL_OK")
