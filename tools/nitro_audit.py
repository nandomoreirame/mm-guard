#!/usr/bin/env python3
"""Read-only nitro audit: sample nitro objects and report which would be written.

Loads the service module and reuses its scan, fingerprint and sanity checks,
so the audit sees memory exactly like the service does. Never traces and
never modifies game memory (read calls only).
"""
import importlib.util
import json
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)
spec = importlib.util.spec_from_file_location(
    "mg", os.path.join(SRC, "mm-guard.py"))
mg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mg)
import linux_backend

USAGE = "usage: nitro_audit.py --secs N --out PATH  (N positive, at most 300)"


def parse_args(argv):
    """Return (secs, out) or print usage and exit 2."""
    try:
        si = argv.index("--secs")
        oi = argv.index("--out")
        secs = float(argv[si + 1])
        out = argv[oi + 1]
    except (ValueError, IndexError):
        print(USAGE)
        sys.exit(2)
    if not 0 < secs <= 300 or out.startswith("-"):
        print(USAGE)
        sys.exit(2)
    return secs, out


def region_perms(regions, addr):
    """Permissions of the region holding addr, from a regions() list."""
    for lo, hi, perms in regions:
        if lo <= addr < hi:
            return perms
    return "?"


def main():
    secs, out = parse_args(sys.argv[1:])
    backend = linux_backend.LinuxBackend()
    mg.BACKEND = backend
    pid = backend.find_pid()
    if pid is None:
        print("game not running")
        sys.exit(1)
    lk = next(x for x in mg.LOCKS if x.name == "nitro")
    mem = backend.attach(pid)
    tracks = {}
    try:
        end = time.time() + secs
        while time.time() < end:
            try:
                regions = backend.regions(pid)
                found = mg.scan_objects(pid, mem, lk)
            except OSError:
                found = []
            for addr in found:
                try:
                    if not mg.obj_ok(mem, lk, addr):
                        ok, val, good = False, None, False
                    else:
                        ok = True
                        val = mg.read_val(mem, lk, addr)
                        good = mg.sane(lk, val)
                except (OSError, struct.error):
                    continue
                t = tracks.get(addr)
                if t is None:
                    t = tracks[addr] = {"samples": 0, "min": val, "max": val,
                                        "changes": 0, "last": val, "perms": "?",
                                        "ok": ok, "good": good}
                else:
                    if val != t["last"]:
                        t["changes"] += 1
                    t["last"] = val
                    if val is not None:
                        if t["min"] is None:
                            t["min"] = t["max"] = val
                        else:
                            t["min"] = min(t["min"], val)
                            t["max"] = max(t["max"], val)
                    t["ok"], t["good"] = ok, good
                t["samples"] += 1
                t["perms"] = region_perms(regions, addr)
            time.sleep(0.5)
        lk.objs = list(tracks)
        try:
            mg.update_mine(mem, lk)
        except (OSError, struct.error):
            pass
        rows = []
        for addr in sorted(tracks):
            t = tracks[addr]
            cur = t["last"]
            writable = (cur is not None and cur == cur
                        and (lk.min_val <= cur or addr == lk.mine)
                        and cur < lk.trigger)
            rows.append({"addr": addr, "perms": t["perms"], "samples": t["samples"],
                         "min": t["min"], "max": t["max"], "changes": t["changes"],
                         "marker_ok": t["ok"], "sane": t["good"],
                         "would_write": bool(writable)})
        print(f"{'addr':>12} {'perms':>6} {'n':>4} {'min':>10} {'max':>10} "
              f"{'chg':>4} {'marker':>6} {'sane':>5} {'write?':>6}")
        for r in rows:
            print(f"{r['addr']:#12x} {r['perms']:>6} {r['samples']:>4} "
                  f"{r['min']!r:>10} {r['max']!r:>10} {r['changes']:>4} "
                  f"{str(r['marker_ok']):>6} {str(r['sane']):>5} "
                  f"{str(r['would_write']):>6}")
        clean = [{k: (None if isinstance(v, float) and not math.isfinite(v) else v)
                          for k, v in r.items()} for r in rows]
        with open(out, "w") as f:
            json.dump({"pid": pid, "secs": secs, "rows": clean}, f)
        print("AUDIT_DONE")
    finally:
        mem.close()


main()
