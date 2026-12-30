"""Spike: dump the first bytes of some live map icon objects (read only)."""
import struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
def dump(addr, n=0x100):
    raw = mem.read(addr, n)
    print(f"== {addr:#x}")
    for i in range(0, n, 16):
        w = struct.unpack_from("<4I", raw, i)
        f = struct.unpack_from("<4f", raw, i)
        print(f"+{i:#04x} " + " ".join(f"{x:08x}" for x in w) + "   " + " ".join(f"{x:.4g}" for x in f))
for a in sys.argv[1:]:
    dump(int(a, 16))
