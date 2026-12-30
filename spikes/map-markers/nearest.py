"""Spike: list the map icons closest to a position (read only). Usage: nearest.py X Z [count]"""
import math, struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
px, pz = float(sys.argv[1]), float(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 12
mgr, = struct.unpack("<Q", mem.read(0x1417f7f20, 8))
base, count = struct.unpack("<QI", mem.read(mgr, 12))
raw = mem.read(base, 0xD0 * count)
rows = []
for i in range(count):
    e = raw[i * 0xD0:(i + 1) * 0xD0]
    x, y, z = struct.unpack_from("<3f", e, 0x10)
    if not all(abs(v) < 1e6 for v in (x, y, z)): continue
    rows.append((math.hypot(x - px, z - pz), i, base + i * 0xD0, x, y, z, struct.unpack_from("<I", e, 0x30)[0], e[0x60], e[0xc8], e[0xc9]))
rows.sort()
print("dist   idx addr        x      y      z     id       type c8 c9")
for d, i, a, x, y, z, ident, t, c8, c9 in rows[:n]:
    print(f"{d:6.0f} {i:4d} {a:#x} {x:7.0f} {y:6.0f} {z:7.0f} {ident:08x} {t:02x} {c8:02x} {c9:02x}")
