"""Spike: save the raw map icon array (stride 0xD0) to a file. Usage: snap.py out.bin"""
import struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
mgr, = struct.unpack("<Q", mem.read(0x1417f7f20, 8))
base, count = struct.unpack("<QI", mem.read(mgr, 12))
raw = mem.read(base, 0xD0 * count)
with open(sys.argv[1], "wb") as f:
    f.write(struct.pack("<QQI", mgr, base, count) + raw)
print("manager", hex(mgr), "array", hex(base), "count", count, "bytes", len(raw))
