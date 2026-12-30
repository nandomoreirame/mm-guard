"""Spike: find code that references a string through RIP-relative lea instructions (read only)."""
import re, struct, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
BASE = 0x140000000
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
targets = {int(a, 16): a for a in sys.argv[1:]}
rx = re.compile(rb"[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", re.S)
for lo, hi, perms in b.regions(pid):
    if "r" not in perms or hi <= BASE or lo >= BASE + 0x6000000:
        continue
    for s in range(lo, hi, 1 << 24):
        try: d = mem.read(s, min(1 << 24, hi - s))
        except OSError: continue
        for m in rx.finditer(d):
            i = m.start()
            if i + 7 > len(d): continue
            disp, = struct.unpack_from("<i", d, i + 3)
            tgt = s + i + 7 + disp
            if tgt in targets:
                print(f"{targets[tgt]} referenced at {s + i:#x}")
