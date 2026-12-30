"""Spike: find the live CMapIcon / CGameMapIcon objects through the compiler RTTI (read only)."""
import struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
BASE = 0x140000000
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
img = [(lo, hi) for lo, hi, p in b.regions(pid) if "r" in p and hi > BASE and lo < BASE + 0x6000000]
def read_all(lo, hi):
    out = b""
    for s in range(lo, hi, 1 << 24):
        try: out += mem.read(s, min(1 << 24, hi - s))
        except OSError: out += bytes(min(1 << 24, hi - s))
    return out
data = {lo: read_all(lo, hi) for lo, hi in img}
def find(needle, align):
    for lo, d in data.items():
        i = d.find(needle)
        while i != -1:
            if (lo + i) % align == 0: yield lo + i
            i = d.find(needle, i + 1)
def vtable_for(name):
    name_at = next(find(name.encode() + b"\0", 1))
    td = name_at - 0x10                                  # TypeDescriptor: vtable ptr, spare, name
    rva = struct.pack("<I", td - BASE)
    for a in find(rva, 4):
        col = a - 12                                     # COL.pTypeDescriptor is at +12
        try: sig, off = struct.unpack("<II", mem.read(col, 8))
        except OSError: continue
        if sig != 1: continue
        ptr = struct.pack("<Q", col)
        for v in find(ptr, 8):
            yield v + 8                                   # the vtable starts after the COL pointer
heap = [(max(lo, 0x80000000), min(hi, 0xC0000000)) for lo, hi, p in b.regions(pid) if "rw" in p and min(hi, 0xC0000000) > max(lo, 0x80000000)]
def instances(vt):
    needle = struct.pack("<Q", vt); out = []
    for lo, hi in heap:
        for s in range(lo, hi, 1 << 24):
            try: d = mem.read(s, min(1 << 24, hi - s))
            except OSError: break
            i = d.find(needle)
            while i != -1:
                if (s + i) % 8 == 0: out.append(s + i)
                i = d.find(needle, i + 1)
    return out
for cls in (".?AVCMapIcon@@", ".?AVCGameMapIcon@@"):
    vts = list(vtable_for(cls))
    print(cls, "vtables", [hex(v) for v in vts])
    for vt in vts:
        inst = instances(vt)
        print("  vtable", hex(vt), "instances", len(inst), [hex(x) for x in inst[:8]])
