"""Spike H2: read ammo count and maximum candidates from the game's ammo table.

Read-only (INV2). Run: /usr/local/lib/mm-guard/python3 -I spikes/ammo/ammo_probe.py <label>
Writes spikes/ammo/dump-<label>.json and prints the table.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mmptrace  # noqa: E402

AOB = "C3 0F B7 40 04 C3"
SKIP = 1
IDS = {0x33F90C70: "rifle", 0xA83A99C8: "shotgun", 0xDE7296A9: "thunderpoon"}
SPAN = 0x100


def main() -> int:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    pid = mmptrace.game_pid()
    if not pid:
        print("game not running")
        return 1
    found = mmptrace.scan(pid, AOB)
    print(f"A: {len(found)} AOB match(es): {[hex(a) for a in found]}")
    if not found:
        return 1
    target = found[0] + SKIP
    _, hit = mmptrace.capture_multi(pid, [(target, None, 1)], 0.6)
    tids = hit[0]
    print(f"A: threads that hit in 0.6 s: {sorted(tids)} (pid {pid})")
    if not tids:
        print("A: no hit; open the weapons inventory and retry")
        return 2
    res, hit2 = mmptrace.capture_multi(pid, [(target, None, 1)], 5.0, tids)
    if not res[0]:
        print("B: no hit in 5 s")
        return 3
    keys = list(res[0])
    rax = mmptrace.regs_dict(keys[0])["rax"]
    print(f"B: first rax = {rax:#x}; distinct rax values: {sorted({mmptrace.regs_dict(k)['rax'] for k in keys})}")
    rows = []
    with open(f"/proc/{pid}/mem", "rb", 0) as mem:
        mem.seek(rax - SPAN)
        data = mem.read(2 * SPAN + 8)
    for off in range(0, len(data) - 7, 8):
        addr = rax - SPAN + off
        eid, c4, c6 = struct.unpack_from("<IHH", data, off)
        rows.append({"addr": addr, "rel": addr - rax, "id": eid, "u16_4": c4, "u16_6": c6,
                     "raw": data[off:off + 8].hex(), "name": IDS.get(eid, "")})
    for r in rows:
        mark = f"  <-- {r['name']}" if r["name"] else ""
        print(f"{r['rel']:+5d} id={r['id']:#010x} +4={r['u16_4']:5d} +6={r['u16_6']:5d} raw={r['raw']}{mark}")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"dump-{label}.json")
    with open(out, "w") as f:
        json.dump({"pid": pid, "rax": rax, "rows": rows}, f, indent=1)
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
