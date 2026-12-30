"""Spike: list ASCII strings in the game image that look related to the map (read only)."""
import re, sys
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid()
words = re.compile(rb"(?i)(minimap|mini_map|map_|_map|poi|marker|waypoint|fog|reveal|discover|hud_icon|mapicon|legend)")
found = {}
with open(f"/proc/{pid}/maps") as maps, open(f"/proc/{pid}/mem", "rb", 0) as mem:
    for line in maps:
        parts = line.split()
        rng, perms = parts[0], parts[1]
        lo, hi = (int(x, 16) for x in rng.split("-"))
        if "r" not in perms or hi <= linux_backend.BASE or lo >= linux_backend.BASE + 0x6000000:
            continue
        try:
            mem.seek(lo); data = mem.read(hi - lo)
        except OSError:
            continue
        for m in re.finditer(rb"[ -~]{6,80}", data):
            s = m.group()
            if words.search(s):
                found.setdefault(s, lo + m.start())
print(len(found))
for s, a in sorted(found.items(), key=lambda kv: kv[1])[:400]:
    print(hex(a), s.decode())
