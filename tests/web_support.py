"""Tiny helpers for the web tests (no pytest in this repository)."""
import contextlib
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))


@contextlib.contextmanager
def raises(exc):
    """Fail unless the block raises exc."""
    try:
        yield
    except exc:
        return
    raise AssertionError(f"{exc.__name__} not raised")


@contextlib.contextmanager
def tmp_dir():
    """A temporary directory as a Path."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


def fixture(fn):
    """Mark fn as a fixture: a plain function or a generator that yields the value."""
    fn.is_fixture = True
    return fn


def run_all(namespace, marker):
    """Run every test_ function, building the fixtures its arguments name, then print the marker."""
    import inspect
    fixtures = {n: f for n, f in namespace.items() if getattr(f, "is_fixture", False)}

    def build(name, stack, made):
        if name in made:
            return made[name]
        if name == "tmp_path":
            made[name] = stack.enter_context(tmp_dir())
            return made[name]
        fn = fixtures[name]
        args = [build(a, stack, made) for a in inspect.signature(fn).parameters]
        if inspect.isgeneratorfunction(fn):
            gen = fn(*args)
            made[name] = next(gen)
            stack.callback(lambda: list(gen))
        else:
            made[name] = fn(*args)
        return made[name]

    for name, fn in list(namespace.items()):
        if name.startswith("test_") and callable(fn):
            with contextlib.ExitStack() as stack:
                made = {}
                fn(*[build(a, stack, made) for a in inspect.signature(fn).parameters])
            print("ok", name)
    print(marker)
