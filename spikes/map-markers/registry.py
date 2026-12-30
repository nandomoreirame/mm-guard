"""Spike: read the game's global map icon array (stride 0xD0, id at +0x30, visible = bit 1 of +0xC9)."""
import collections, struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
mgr, = struct.unpack("<Q", mem.read(0x1417f7f20, 8))
base, count = struct.unpack("<QI", mem.read(mgr, 12))
print("manager", hex(mgr), "array", hex(base), "count", count)
raw = mem.read(base, 0xD0 * count)
els = [raw[i * 0xD0:(i + 1) * 0xD0] for i in range(count)]
u = lambda e, o: struct.unpack_from("<I", e, o)[0]
print("visible bit:", collections.Counter((e[0xc9] >> 1) & 1 for e in els))
print("byte +0xc9:", collections.Counter(e[0xc9] for e in els).most_common(8))
for off in range(0, 0xD0, 4):
    c = collections.Counter(u(e, off) for e in els)
    if 2 <= len(c) <= 12:
        print(f"u32 +{off:#04x}: {len(c)} distinct", c.most_common(6))
print("first 4 elements (hex words):")
for e in els[:4]:
    print(" ".join(f"{u(e, o):08x}" for o in range(0, 0xD0, 4)))
print("tail bytes (+0xb0..+0xd0) of 12 elements:")
for e in els[:12]:
    t = e[0xb0:0xd0]
    print(" ".join(f"{x:02x}" for x in t), "|", "".join(chr(x) if 32 <= x < 127 else "." for x in t))
