"""Spike: hide or show every map icon of one type (+0x60 low byte), with a restore file.
Usage: toggle.py hide|show|restore TYPE_HEX   (restores from /tmp-style file next to the script)."""
import json, os, struct, sys, time
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
VT = 0x1412637a0
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
mode, typ = sys.argv[1], int(sys.argv[2], 16)
state = sys.argv[3] if len(sys.argv) > 3 else "/tmp/claude-1000/s/670959221864/scratchpad/map_toggle_state.json"
mgr, = struct.unpack("<Q", mem.read(0x1417f7f20, 8))
base, count = struct.unpack("<QI", mem.read(mgr, 12))
def els():
    raw = mem.read(base, 0xD0 * count)
    for i in range(count):
        yield base + i * 0xD0, raw[i * 0xD0:(i + 1) * 0xD0]
if mode in ("hide", "show"):
    saved = {}
    for addr, e in els():
        if struct.unpack_from("<Q", e, 0)[0] != VT or e[0x60] != typ or e[0xc8] != 0:
            continue
        saved[hex(addr)] = e[0xc9]
        new = (e[0xc9] & 0xFD) | (2 if mode == "show" else 0)
        mem.write(addr + 0xc9, bytes([new]))
    json.dump(saved, open(state, "w"))
    print(mode, "type", hex(typ), "elements", len(saved))
    time.sleep(3)
    still = sum(1 for a, e in els() if hex(a) in saved and ((e[0xc9] >> 1) & 1) == (1 if mode == "show" else 0))
    print("after 3 s still", mode, "ed:", still, "of", len(saved))
else:
    saved = json.load(open(state))
    for a, v in saved.items():
        mem.write(int(a, 16) + 0xc9, bytes([v]))
    print("restored", len(saved))
