"""Spike: clear or set the visible bit on specific map icon elements. Usage: hide7.py hide|show|restore idx,idx,..."""
import json, struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
mode = sys.argv[1]
mgr, = struct.unpack("<Q", mem.read(0x1417f7f20, 8))
base, count = struct.unpack("<QI", mem.read(mgr, 12))
state = "/tmp/claude-1000/s/670959221864/scratchpad/map_hide7.json"
if mode == "restore":
    for a, v in json.load(open(state)).items():
        mem.write(int(a, 16) + 0xc9, bytes([v]))
    print("restored")
else:
    saved = {}
    for i in (int(x) for x in sys.argv[2].split(",")):
        a = base + i * 0xD0
        cur = mem.read(a + 0xc9, 1)[0]
        assert struct.unpack("<Q", mem.read(a, 8))[0] == 0x1412637a0
        saved[hex(a)] = cur
        mem.write(a + 0xc9, bytes([(cur & 0xFD) | (2 if mode == "show" else 0)]))
    json.dump(saved, open(state, "w"))
    print(mode, len(saved), {a: f"{v:02x}->{mem.read(int(a, 16) + 0xc9, 1)[0]:02x}" for a, v in saved.items()})
