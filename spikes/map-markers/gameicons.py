"""Spike: statistics over the live CGameMapIcon objects (read only)."""
import collections, struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
VT = 0x1412637a0
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
heap = [(max(lo, 0x80000000), min(hi, 0xC0000000)) for lo, hi, p in b.regions(pid) if "rw" in p and min(hi, 0xC0000000) > max(lo, 0x80000000)]
needle = struct.pack("<Q", VT); objs = []
for lo, hi in heap:
    for s in range(lo, hi, 1 << 24):
        try: d = mem.read(s, min(1 << 24, hi - s))
        except OSError: break
        i = d.find(needle)
        while i != -1:
            if (s + i) % 8 == 0: objs.append(s + i)
            i = d.find(needle, i + 1)
print("objects", len(objs))
rows = []
for a in objs:
    try: rows.append((a, mem.read(a, 0x140)))
    except OSError: pass
print("byte +0xc9:", collections.Counter(r[0xc9] for _, r in rows).most_common(8))
print("bits0..7 of +0xc9 set count:", [sum(1 for _, r in rows if r[0xc9] >> k & 1) for k in range(8)])
print("u8 +0xc8:", collections.Counter(r[0xc8] for _, r in rows).most_common(6))
print("u8 +0xca:", collections.Counter(r[0xca] for _, r in rows).most_common(10))
print("u8 +0xcb:", collections.Counter(r[0xcb] for _, r in rows).most_common(6))
for off in (0x40, 0x60, 0x64, 0xc0, 0xc4, 0xcc, 0xd0):
    c = collections.Counter(struct.unpack_from("<I", r, off)[0] for _, r in rows)
    print(f"u32 +{off:#x}: {len(c)} distinct", c.most_common(5))
