"""Checks for mm-fill --json. Run: python3 tests/test_mm_fill.py"""
import contextlib
import importlib.util
from importlib.machinery import SourceFileLoader
import io
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RESPONSE = '{"service": "active"}'


def load_cli(tmp, name):
    """Import a fresh mm-fill bound to tmp as XDG_RUNTIME_DIR."""
    os.environ["XDG_RUNTIME_DIR"] = tmp
    for mod in [m for m in list(sys.modules) if m.startswith("mmfill")]:
        del sys.modules[mod]
    spec = importlib.util.spec_from_loader(
        name, SourceFileLoader(name, os.path.join(HERE, "..", "src", "mm-fill")))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    return spec, mod


def respond_until(mod, seen, stop):
    """Fake service: answer every request with RESPONSE once."""
    while not stop.is_set():
        req = getattr(mod, "REQ", None)
        res = getattr(mod, "RES", None)
        if req is None or res is None or not os.path.exists(req):
            time.sleep(0.01)
            continue
        with open(req) as f:
            seen.append(f.read())
        try:
            os.remove(req)
        except OSError:
            pass
        with open(res, "w") as f:
            f.write(RESPONSE)
        return


def run_cli(argv, mod_name):
    """Run mm-fill main with argv; return (exit_code, stdout, stderr, seen)."""
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "mm-guard"))
        spec, mod = load_cli(tmp, mod_name)
        seen, stop = [], threading.Event()
        worker = threading.Thread(target=respond_until, args=(mod, seen, stop))
        old_argv = sys.argv
        sys.argv = argv
        out, err, code = io.StringIO(), io.StringIO(), 0
        try:
            worker.start()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    spec.loader.exec_module(mod)
                except SystemExit as e:
                    code = e.code
        finally:
            stop.set()
            worker.join(timeout=20)
            sys.argv = old_argv
        assert not worker.is_alive()
        return code, out.getvalue(), err.getvalue(), seen


def test_json_prints_raw_response():
    code, out, _, seen = run_cli(["mm-fill", "--json", "status"], "mmfill_json")
    assert code == 0
    assert out == RESPONSE
    assert seen == ["status"]


def test_without_json_prints_the_same_text():
    code, out, _, seen = run_cli(["mm-fill", "status"], "mmfill_plain")
    assert code == 0
    assert out == RESPONSE
    assert seen == ["status"]


def test_bare_json_defaults_to_status():
    code, out, _, seen = run_cli(["mm-fill", "--json"], "mmfill_bare")
    assert code == 0
    assert out == RESPONSE
    assert seen == ["status"]


def test_missing_service_dir_fails_with_usage_error():
    with tempfile.TemporaryDirectory() as tmp:
        spec, mod = load_cli(os.path.join(tmp, "no-such-dir"), "mmfill_missing")
        old_argv = sys.argv
        sys.argv = ["mm-fill", "--json", "status"]
        out, err, code = io.StringIO(), io.StringIO(), 0
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    spec.loader.exec_module(mod)
                except SystemExit as e:
                    code = e.code
        finally:
            sys.argv = old_argv
        assert code != 0  # sys.exit with a message exits 1 at the interpreter
        assert "is not running" in str(code) + err.getvalue() + out.getvalue()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("MMFILL_OK")
