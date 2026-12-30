"""Spike: diff two snapshots of the map icon array (read only). Usage: diff.py before.bin after.bin"""
import collections, struct, sys
def load(p):
    d = open(p, "rb").read()
    mgr, base, count = struct.unpack_from("<QQI", d, 0)
    raw = d[20:]
    return base, count, [raw[i * 0xD0:(i + 1) * 0xD0] for i in range(count)]
b0, n0, A = load(sys.argv[1]); b1, n1, B = load(sys.argv[2])
print("array", hex(b0), "->", hex(b1), "count", n0, "->", n1)
n = min(n0, n1)
changed = [i for i in range(n) if A[i] != B[i]]
print("elements changed:", len(changed))
offs = collections.Counter()
for i in changed:
    for o in range(0xD0):
        if A[i][o] != B[i][o]: offs[o] += 1
print("byte offsets that changed (offset: elements):", sorted(offs.items()))
print("first changed elements:")
for i in changed[:12]:
    diffs = [(o, A[i][o], B[i][o]) for o in range(0xD0) if A[i][o] != B[i][o]]
    print(i, [(hex(o), f"{x:02x}->{y:02x}") for o, x, y in diffs][:10])
