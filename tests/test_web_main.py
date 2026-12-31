"""Checks for the mm_web entry point. Run: python3 tests/test_web_main.py"""
import contextlib
import io
import os
import sys

from web_support import run_all
from mm_web import __main__ as entry


def test_checkout_serves_web_dist():
    path = os.path.normpath(entry.default_static())
    assert path.endswith(os.path.join("web", "dist")), path


def test_a_packaged_build_serves_web_next_to_the_bundle():
    sys.frozen, sys._MEIPASS = True, "/opt/bundle"
    try:
        assert entry.default_static() == "/opt/bundle/web"
    finally:
        del sys.frozen, sys._MEIPASS


def test_an_address_outside_tailscale_is_refused():
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        assert entry.main(["--bind", "0.0.0.0"]) == 2
        assert entry.main(["--bind", "192.168.1.5"]) == 2
    assert "refusing to listen" in err.getvalue()


if __name__ == "__main__":
    run_all(globals(), "WEB_MAIN_OK")
