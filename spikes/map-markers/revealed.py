"""Spike: show the fields of the icons that became visible between two snapshots (read only)."""
import collections, struct, sys
def load(p):
    d = open(p, "rb").read()
    base, count = struct.unpack_from("<QI", d, 8)
    raw = d[20:]
    return base, [raw[i * 0xD0:(i + 1) * 0xD0] for i in range(count)]
b, A = load(sys.argv[1]); _, B = load(sys.argv[2])
rev = [i for i in range(len(A)) if not (A[i][0xc9] >> 1) & 1 and (B[i][0xc9] >> 1) & 1]
print("became visible:", rev)
u = lambda e, o: struct.unpack_from("<I", e, o)[0]
f = lambda e, o: struct.unpack_from("<f", e, o)[0]
print("idx  addr         id       +34      +38      +40      +48      +60      +64      +68      pos(+10..)")
for i in rev:
    e = B[i]
    print(f"{i:4d} {b + i * 0xD0:#x} {u(e,0x30):08x} {u(e,0x34):08x} {u(e,0x38):08x} {u(e,0x40):08x} {u(e,0x48):08x} {u(e,0x60):08x} {u(e,0x64):08x} {u(e,0x68):08x} {f(e,0x10):.0f} {f(e,0x14):.0f} {f(e,0x18):.0f}")
print("type candidate +0x60 low byte over all elements:", collections.Counter(e[0x60] for e in B).most_common(12))
print("visible now:", sum((e[0xc9] >> 1) & 1 for e in B), "of", len(B))
