"""Spike: tabulate the live CMapIcon objects (read only)."""
import struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
VT = 0x1412857d8
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
heap = [(max(lo, 0x80000000), min(hi, 0xC0000000)) for lo, hi, p in b.regions(pid) if "rw" in p and min(hi, 0xC0000000) > max(lo, 0x80000000)]
needle = struct.pack("<Q", VT); out = []
for lo, hi in heap:
    for s in range(lo, hi, 1 << 24):
        try: d = mem.read(s, min(1 << 24, hi - s))
        except OSError: break
        i = d.find(needle)
        while i != -1:
            if (s + i) % 8 == 0: out.append(s + i)
            i = d.find(needle, i + 1)
print(len(out))
print("addr        +08 +0c +14 +18 | +24 +28 +2c +30 +34 | +a8 +ac   pos(xyz)")
for a in sorted(out):
    raw = mem.read(a, 0x100)
    u = lambda o: struct.unpack_from("<I", raw, o)[0]
    f = lambda o: struct.unpack_from("<f", raw, o)[0]
    print(f"{a:#x} {u(8):x} {u(0xc):x} {u(0x14):08x} {u(0x18):x} | {u(0x24):04x} {u(0x28):08x} {u(0x2c):x} {u(0x30):x} {u(0x34):04x} | {f(0xa8):g} {f(0xac):g}  {f(0xd0):.0f} {f(0xd4):.0f} {f(0xd8):.0f}")
