"""Checks for MemoryBackend/LinuxBackend. Run: python3 tests/test_backends.py"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import linux_backend as lb
import memory_backend as mb

CHILD = (
    "import ctypes, sys\n"
    "pat = bytes.fromhex('deadbeefcafebabe')\n"
    "buf = ctypes.create_string_buffer(8)\n"
    "ctypes.memmove(buf, pat, 8)\n"
    "print(ctypes.addressof(buf), flush=True)\n"
    "sys.stdin.readline()\n"
    "print(bytes(buf).hex(), flush=True)\n"
    "sys.stdin.readline()\n"
)

AOB = "DE AD BE EF CA FE BA BE"


def start_child():
    return subprocess.Popen(
        [sys.executable, "-c", CHILD],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )


def read_hex_line(proc):
    return proc.stdout.readline().strip()


def test_find_pid_missing():
    be = lb.LinuxBackend(name="no-such-process-xyz")
    assert be.find_pid() is None


def test_read_write_scan_regions():
    proc = start_child()
    try:
        addr = int(read_hex_line(proc))
        page = addr & ~0xFFF
        be = lb.LinuxBackend(name="x", base=page, span=0x10000)
        pid = proc.pid
        mem = be.attach(pid)
        try:
            assert mem.read(addr, 8) == bytes.fromhex("deadbeefcafebabe")
            mem.write(addr, bytes.fromhex("0102030405060708"))
            proc.stdin.write("go\n")
            proc.stdin.flush()
            assert read_hex_line(proc) == "0102030405060708"
        finally:
            mem.close()
        hits = be.scan(pid, AOB)
        assert addr not in hits  # pattern changed by the write above
        mem2 = be.attach(pid)
        try:
            mem2.write(addr, bytes.fromhex("deadbeefcafebabe"))
        finally:
            mem2.close()
        assert addr in be.scan(pid, AOB)
        regs = be.regions(pid)
        assert any(lo <= addr < hi and "rw" in perms for lo, hi, perms in regs)
    finally:
        try:
            proc.stdin.write("bye\n")
            proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass
        proc.wait(timeout=10)


def test_unmapped_raises_and_child_survives():
    proc = start_child()
    try:
        addr = int(read_hex_line(proc))
        be = lb.LinuxBackend(name="x", base=0x1000, span=0x10000)
        mem = be.attach(proc.pid)
        try:
            for fn in (lambda: mem.read(0x10, 4), lambda: mem.write(0x10, b"\x00" * 4)):
                try:
                    fn()
                except OSError:
                    pass
                else:
                    raise AssertionError("unmapped access must raise OSError")
            assert mem.read(addr, 8) == bytes.fromhex("deadbeefcafebabe")
        finally:
            mem.close()
        assert proc.poll() is None
    finally:
        try:
            proc.stdin.write("go\n")
            proc.stdin.flush()
            read_hex_line(proc)
            proc.stdin.write("bye\n")
            proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass
        proc.wait(timeout=10)


def test_capture_breakpoints_converts_tuples():
    be = lb.LinuxBackend(name="x")
    seen = {}
    real = lb.capture_multi
    try:
        lb.capture_multi = lambda pid, specs, secs=0, only_tids=None: (
            [{(1, 2): 3}, {(4, 5): 1, (6, 7): 2}],
            [{11}, {22}],
        )
        results, tids = be.capture_breakpoints(123, [("a", None, 1), ("b", None, 2)], 0.1)
        assert results == [[{"r15": 1, "r14": 2}], [{"r15": 4, "r14": 5}, {"r15": 6, "r14": 7}]]
        assert tids == [{11}, {22}]
        assert isinstance(results[0][0], dict)
    finally:
        lb.capture_multi = real


def test_protocols_have_one_line_docstrings():
    import inspect

    for cls in (mb.Memory, mb.MemoryBackend):
        assert inspect.isclass(cls)
        for name in cls.__protocol_attrs__ if hasattr(cls, "__protocol_attrs__") else dir(cls):
            if name.startswith("_"):
                continue
            fn = getattr(cls, name, None)
            doc = getattr(fn, "__doc__", "") or ""
            assert len([ln for ln in doc.strip().splitlines() if ln.strip()]) == 1, name
    src = open(os.path.join(HERE, "..", "src", "memory_backend.py")).read()
    assert "ctypes" not in src and "/proc" not in src


def test_game_build_reads_size_and_pe_timestamp_of_the_mapped_exe():
    import struct
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        exe = os.path.join(tmp, "MadMax.exe")
        head = bytearray(0x200)
        head[0:2] = b"MZ"
        struct.pack_into("<I", head, 0x3C, 0x80)
        head[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<I", head, 0x80 + 8, 0x5628A448)
        with open(exe, "wb") as f:
            f.write(bytes(head) + b"\0" * 0x1000)
        child = (
            "import mmap, sys\n"
            f"f = open({exe!r}, 'rb')\n"
            "m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)\n"
            "print('ready', flush=True)\n"
            "sys.stdin.readline()\n")
        proc = subprocess.Popen([sys.executable, "-c", child],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                text=True, bufsize=1)
        try:
            assert proc.stdout.readline().strip() == "ready"
            be = lb.LinuxBackend(name="MadMax.exe")
            assert be.game_build(proc.pid) == f"{0x1200}:5628a448"
            assert lb.LinuxBackend(name="other.exe").game_build(proc.pid) is None
        finally:
            proc.stdin.write("bye\n")
            proc.stdin.flush()
            proc.wait(timeout=10)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("BACKENDS_OK")
