#!/usr/bin/env python3
"""Keep Mad Max (Proton) stats topped up: Magnum Opus health, canteen, nitro,
rifle ammo, fuel and Max health.

Waits for MadMax.exe and goes back to waiting when it exits.
- Car health: pointer chain from MadMax.exe+0x17FF3B0, resolved every tick.
- Everything else: the object is captured with a hardware breakpoint
  (a short traced window), checked by a fingerprint before every write, and
  captured again
  only when the check fails. All pending captures share one short window, with
  a growing wait after a miss, so the game is almost never traced. Once a lock has been captured, only the
  threads that ran its instruction are traced next time.
Needs CAP_SYS_PTRACE (see install-mm-guard.sh).
Usage: mm-guard.py [--once] [--auto nitro,water,...]
  --auto limits what is kept topped up on its own (default: everything, with
  "car" for the Magnum Opus health). Every resource can still be filled on
  demand with mm-fill.
"""
import json
import math, os, re, signal, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import linux_backend

BACKEND = None  # MemoryBackend set by main; tests replace it with a fake

BASE = 0x140000000
CAR_START = BASE + 0x17FF3B0
CAR_OFFS = [0x740, 0x0, 0x20, 0xBD8, 0x298, 0x128, 0x2A0]   # applied in this order
CAR_REPAIR_START = 90.0   # the automatic repair starts below this and goes on up to 100
CAR_REPAIR_RATE = 2.0     # percent per second: slow on purpose
CAR_REPAIR = {"active": False, "last": None}
HEAL_START, HEAL_RATE, HEAL_FULL = 900.0, 20.0, 1000.0   # automatic health at the base 1000: starts below 90%, 2% a second
HEALTH_PEAK = [1000.0]    # the biggest health seen: upgrades and saves raise the bar above 1000 (the heal mode scales with it)
HEAL = {"active": False, "last": None}
GOD_LOCKED = ("heal", "car")   # automatic modes that cannot run while godmode is on
WAIT = 3.0
WINDOW_SECS = 0.6          # one capture window for every pending lock
WINDOW_GAP = 5.0           # minimum time between two windows
BACK_MIN, BACK_MAX = 8.0, 60.0
SCAN_LO, SCAN_HI = 0x80000000, 0xC0000000   # game heap where the objects live
SCAN_GAP, SCAN_MAX = 15.0, 45.0   # read-only recovery scan: gap grows while nothing is found

class Lock:
    """A number at obj+off, where obj is a register value at an instruction.

    fp is a fingerprint {offset: uint32} checked before every write. The value
    is put back at fill once it drops below trigger (and is at least min_val).
    With multi, every captured object that passes the fingerprint is handled
    (idle objects of other vehicles sit at 0, below min_val).
    """
    def __init__(self, name, aob, reg, off, fill, fp, trigger=None, multi=False,
                 min_val=0.0, fmt="<f", cond=None, full=None, hint="", skip=0, scan=False,
                 maxsane=None, fresh=False, scan_fp=None, learn_id=False):
        self.scan_fp = scan_fp      # stricter fingerprint for the scan; fp still guards captures and writes
        self.learn_id = learn_id    # a captured record with a new id at +0 is added to scan_fp (see learn_scan_id)
        self.maxsane, self.fresh = maxsane, fresh   # maxsane: refuse to write above this; fresh: never trust an old capture
        self.scan, self.next_scan, self.scan_gap = scan, 0.0, SCAN_GAP   # scan: find objects by fingerprint, no tracing
        self.peak = 0.0                                     # highest charge seen below our own fill value
        self.next_look = 0.0                                # status: next time it may scan for objects
        self.name, self.aob, self.reg, self.off = name, aob, reg, off
        self.fill, self.fp, self.multi, self.min_val = fill, fp, multi, min_val
        self.fmt, self.cond, self.skip = fmt, cond, skip     # skip: bytes from the AOB match to the instruction
        self.full = fill if full is None else full        # value written by mm-fill
        self.hint = hint                                  # what to do when no object is known
        self.trigger = fill if trigger is None else trigger
        self.target = None
        self.tids = None          # threads that ran this instruction last time
        self.guessed = False      # already tried the threads of the other locks
        self.last_log = 0.0
        self.mine = None          # multi: the player's object (see update_mine)
        self.last, self.drops, self.opeak = {}, {}, {}   # multi: last value, drops seen and highest value per object
        self.peak_owner = None    # multi: the object lk.peak was learned from
        self.objs = []
        self.next_try = 0.0
        self.delay = BACK_MIN

LOCKS = [
    # canteen: movss xmm0,[rcx+0C] with rdi == 0x48; 0..1000, drains to 10%, back at 90%.
    # The stat record {hash 0xC5326494, type 8 at +8, float at +0xC} also holds it (each sip
    # takes 200 and heals 200): the scan finds it with plain reads, a capture is the fallback.
    Lock("water", "F3 0F 10 41 0C 48 8B", "rcx", 0xC, 900.0, {8: 8},
         trigger=100.0, cond=("rdi", 0x48), full=1000.0, hint="get out of the car and look at the canteen",
         scan=True, scan_fp={0: 0xC5326494, 8: 8}),
    # nitro: object with marker 0x8D5613DD at +0x38; float charge, max about 4; the automatic mode keeps it
    # at the capacity the game showed (any shortfall is refilled at once)
    Lock("nitro", "0F 29 74 24 20 48 8B 3B", "rcx", 0x0, 4.0, {0x38: 0x8D5613DD},
         trigger=4.0, multi=True, min_val=0.01, scan=True, hint="get in a vehicle with nitro"),
    # rifle ammo: entry {id 0x33F90C70, u16 count} in the 8-byte ammo table (same
    # instruction as the Thunderpoon). Refill target 99.
    Lock("rifle", "C3 0F B7 40 04 C3", "rax", 0x4, 99, {0: 0x33F90C70},
         fmt="<H", skip=1, hint="open the weapons inventory"),
    # Max health: mov eax,[rcx+1C]; 0..1000. In godmode: below 5% (50) back at 90%. min_val 1 leaves
    # death alone; vtable 0x141289298 at +0 identifies the object.
    Lock("health", "8B 41 1C 89 47 FC", "rcx", 0x1C, 900.0, {0: 0x41289298, 4: 0x1},
         trigger=50.0, min_val=1.0, full=1000.0, scan=True, maxsane=4000.0,
         hint="try again in a few seconds"),
    # shotgun: same table and instruction; id 0xA83A99C8 (seen in the ammo spike dump).
    # Refill target is 99 for every weapon, counting what is loaded: the bag gets 99 minus the shells in
    # the weapon right now (ammo_bag_target). The belt tops out at 7/15/15 (levels 1..5), but the game does not clamp
    # what we write: 99 was written and kept, and it counts down as it is used.
    Lock("shotgun", "C3 0F B7 40 04 C3", "rax", 0x4, 99, {0: 0xA83A99C8},
         fmt="<H", skip=1, hint="open the weapons inventory"),
    # Thunderpoon: entry {id 0xDE7296A9, u16 count} in the 8-byte ammo table; rax at
    # movzx eax,[rax+4] (the AOB starts one byte before it). Refill target 99.
    Lock("thunder", "C3 0F B7 40 04 C3", "rax", 0x4, 99, {0: 0xDE7296A9},
         fmt="<H", skip=1, hint="open the weapons inventory"),
    # Fury: movss xmm1,[rax+rbx] when r12 == 0x5F; the float is at rbx+eax, 0..750 (the
    # table's "max" is 750). Captured fresh at every request (the record has no fingerprint).
    Lock("fury", "F3 0F 10 0C 18 48", "rbx+eax", 0x0, 750.0, {}, cond=("r12", 0x5F),
         full=750.0, maxsane=1500.0, fresh=True, hint="start a fight"),
    # car fuel: movss [rbx+0C],xmm0 on a stat record {id at +0, type 4 at +8, float at +0xC}.
    # Three ids were seen: 0x5AEFC271 ("economy_resource.fuel"), 0x07CDE9F2 and 0xC016F8DB, so
    # the id changes with the game state. The scan wants a known id; a ptrace capture only needs
    # the type, and an id it captures is learned, so the next scan finds the record with no
    # tracing. A full tank is about 44 on the first car and above 48 on an upgraded one: the
    # highest value seen becomes the tank size (status max and fill). Auto: below 35 back at 40.
    Lock("fuel", "F3 0F 11 43 0C 76", "rbx", 0xC, 40.0, {8: 4}, trigger=35.0,
         full=44.0, scan=True, hint="drive for a moment",
         scan_fp={0: (0x5AEFC271, 0x07CDE9F2, 0xC016F8DB), 8: 4}, learn_id=True),
]

AUTO = {lk.name: True for lk in LOCKS}   # automatic modes kept topped up; mm-fill auto= changes it
AUTO["car"] = True

def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)

def read_struct(mem, addr, fmt):
    return struct.unpack(fmt, mem.read(addr, struct.calcsize(fmt)))[0]

def ptr(mem, addr):
    return read_struct(mem, addr, "<Q")

def car_addr(mem):
    a = CAR_START
    for off in CAR_OFFS[:-1]:
        a = ptr(mem, a) + off
        if not 0x10000 < a < 0x7FFFFFFFFFFF:
            raise OSError("bad pointer")
    return ptr(mem, a) + CAR_OFFS[-1]

def reg_val(regs, name):
    return regs["rax"] & 0xFFFFFFFF if name == "eax" else regs[name]

def obj_of(lk, regs):
    """The object address: one register, or a sum such as "rbx+eax" (eax = low 32 bits of rax)."""
    return sum(reg_val(regs, part) for part in lk.reg.split("+"))

def fp_ok(mem, fp, obj):
    """Every {offset: uint32} of fp matches; a tuple value accepts any of its ids."""
    try:
        for off, want in fp.items():
            got = read_struct(mem, obj + off, "<I")
            if got != want and not (isinstance(want, tuple) and got in want):
                return False
    except (OSError, struct.error):
        return False
    return True

def obj_ok(mem, lk, obj):
    """The guard before every write. A lock that learns ids also wants a known one, so a
    stale record that merely has the right type is never written."""
    if lk.learn_id and lk.scan_fp and not fp_ok(mem, lk.scan_fp, obj):
        return False
    return fp_ok(mem, lk.fp, obj)

def read_val(mem, lk, obj):
    return read_struct(mem, obj + lk.off, lk.fmt)

def needs_capture(mem, lk):
    """No object yet, or (multi) none of them holds a charge, so ours may be missing."""
    if lk.fresh:
        lk.objs = []                          # the address is only good for the moment it was captured
        return True
    lk.objs = [o for o in lk.objs if obj_ok(mem, lk, o)]
    if not lk.objs:
        return True
    if lk.multi:
        try:
            return not any(0 < read_val(mem, lk, o) <= lk.fill * 2 for o in lk.objs)
        except (OSError, struct.error):
            return True
    return False

def learn_scan_id(mem, lk, obj):
    """Add the id at +0 of a captured record to the scan fingerprint; true when it was new.
    Only for locks that opt in, only for a non-zero id, and only for a believable value."""
    if not (lk.learn_id and lk.scan_fp and 0 in lk.scan_fp):
        return False
    try:
        ident = read_struct(mem, obj, "<I")
        value = read_val(mem, lk, obj)
    except (OSError, struct.error):
        return False
    known = lk.scan_fp[0] if isinstance(lk.scan_fp[0], tuple) else (lk.scan_fp[0],)
    if ident == 0 or ident in known or not sane(lk, value):
        return False
    lk.scan_fp[0] = known + (ident,)
    log(f"{lk.name}: learned the record id {ident:#x}")
    return True

def scan_objects(pid, mem, lk):
    """Find objects by their fingerprint with plain reads (nothing can freeze)."""
    fp = lk.scan_fp or lk.fp
    off, want = next(iter(fp.items()))
    needles = [struct.pack("<I", w) for w in (want if isinstance(want, tuple) else (want,))]
    found = []
    for lo, hi, perms in BACKEND.regions(pid):
        if "rw" not in perms:
            continue
        lo, hi = max(lo, SCAN_LO), min(hi, SCAN_HI)
        for start in range(lo, hi, 1 << 24):
            try:
                data = mem.read(start, min(1 << 24, hi - start))
            except OSError:
                break
            for needle in needles:
                i = data.find(needle)
                while i != -1:
                    obj = start + i - off
                    if i % 4 == 0 and obj > 0 and fp_ok(mem, fp, obj) and obj not in found:
                        found.append(obj)
                    i = data.find(needle, i + 1)
    return found

def rescan(pid, mem, lk):
    """Add the objects of a scan-enabled lock; true when something new showed up."""
    lk.next_scan = time.time() + lk.scan_gap
    new = []
    for o in scan_objects(pid, mem, lk):
        try:
            if o not in lk.objs and sane(lk, read_val(mem, lk, o)):
                new.append(o)
        except (OSError, struct.error):
            pass
    if new:
        lk.objs += new
        lk.scan_gap = SCAN_GAP
        log(f"{lk.name}: found by scan, {len(new)} object(s)")
        if lk.name == "health":
            for o in new:                  # a new object is a new save: its bar may differ
                if calibrate_health(mem, lk, o) is not None:
                    break
    else:
        lk.scan_gap = min(lk.scan_gap * 2, SCAN_MAX)
    return bool(new)

def run_window(pid, mem, pending, secs=WINDOW_SECS):
    specs = []
    for lk in pending:
        if lk.target is None:
            found = BACKEND.scan(pid, lk.aob)
            lk.target = found[0] + lk.skip if found else 0
        if lk.target:
            def pred(r, lk=lk):
                if lk.cond and r[lk.cond[0]] != lk.cond[1]:
                    return False
                return fp_ok(mem, lk.fp, obj_of(lk, r))     # loose: a new id is learned after the capture
            specs.append((lk, (lk.target, pred, 20 if lk.multi else 1)))
    if not specs:
        return
    # Trace few threads: the ones that ran this instruction last time, or else the
    # threads of the other locks (the game logic seems to live there). Only a
    # second miss falls back to every thread.
    guess = set().union(*[x.tids for x in LOCKS if x.tids])
    only, full = set(), False
    for lk, _ in specs:
        if lk.tids:
            only |= lk.tids
        elif guess and not lk.guessed:
            lk.guessed = True
            only |= guess
        else:
            full = True
    only = None if full or not only else only
    results, hit_tids = BACKEND.capture_breakpoints(pid, [sp for _, sp in specs], secs, only)
    now = time.time()
    for (lk, _), seen, tids in zip(specs, results, hit_tids):
        objs = []
        for regs in seen:
            o = obj_of(lk, regs)
            if o not in objs:
                objs.append(o)
        lk.tids = tids or None
        if objs:
            for o in objs:
                learn_scan_id(mem, lk, o)
            log(f"{lk.name}: captured {[hex(o + lk.off) for o in objs]}")
            lk.guessed = False
            lk.objs = (lk.objs + [o for o in objs if o not in lk.objs]) if lk.multi else objs[:1]
            lk.delay = BACK_MIN
        else:
            lk.delay = min(lk.delay * 2, BACK_MAX)
        lk.next_try = now + lk.delay

def sane(lk, v):
    """A real charge: exactly 0, or between min_val and twice the fill. Rejects stale
    memory that still carries the marker (integers read as floats: 4e-45, or 7e31)."""
    top = AMMO_CEILING if lk.name in AMMO_MAX else lk.fill * 2
    if lk.name == "health" and lk.maxsane:
        top = lk.maxsane          # Longevity lifts the bar well past twice the base fill
    return v == 0 or lk.min_val <= v <= top

NITRO_DROP = 0.2          # a fall bigger than this between two looks is a boost being used

def mine_confirmed(lk):
    """True once the player's object was seen losing a charge (other vehicles can sit at any value)."""
    return lk.mine is not None and lk.drops.get(lk.mine, 0) >= 1

def update_mine(mem, lk):
    """Find the player's object. Every vehicle has one, and the idle ones of others may hold
    any charge, so the highest value proves nothing. The player's object is the one whose
    charge is seen dropping (the boost being used) most often. Until one was seen dropping,
    the highest charged object is only a guess (mine_confirmed is False)."""
    for table in (lk.last, lk.drops, lk.opeak):
        for o in [o for o in table if o not in lk.objs]:
            del table[o]
    for o in lk.objs:
        try:
            v = read_val(mem, lk, o)
        except (OSError, struct.error):
            continue
        if not sane(lk, v):
            continue
        before = lk.last.get(o)
        if before is not None and before - v > NITRO_DROP and before <= NITRO_MAX_CHARGES:
            lk.drops[o] = lk.drops.get(o, 0) + 1
        lk.last[o] = v
        if 0 < v <= NITRO_MAX_CHARGES:
            lk.opeak[o] = max(lk.opeak.get(o, 0.0), v)
    if lk.mine not in lk.objs:
        lk.mine = None
    top = max(lk.objs, key=lambda o: lk.drops.get(o, 0), default=None)
    if top is not None and lk.drops.get(top, 0) >= 1 and (
            lk.mine is None or lk.drops[top] > lk.drops.get(lk.mine, 0)):
        lk.mine = top
    if mine_confirmed(lk):
        # the capacity is the player's object's own, never another vehicle's
        base = lk.opeak.get(lk.mine, 0.0)
        lk.peak = base if lk.peak_owner != lk.mine else max(lk.peak, base)
        lk.peak_owner = lk.mine
    elif lk.mine is None:
        best, best_v = None, 0.0
        for o in lk.objs:
            v = lk.last.get(o, 0.0)
            if v > best_v:
                best, best_v = o, v
        lk.mine = best

NITRO_MAX_CHARGES = 6.0

def observe_nitro(lk, v):
    """Learn the charge capacity from what the game itself reaches (our writes never exceed it)."""
    if 0 < v <= NITRO_MAX_CHARGES:
        lk.peak = max(lk.peak, v)

def nitro_capacity(lk):
    """Whole charges of this save, or None while the game has not shown any yet."""
    n = int(lk.peak + 1e-6)
    return float(n) if n >= 1 else None

def apply_locks(mem, once):
    eff = active_auto()
    for lk in LOCKS:
        if lk.name not in eff:
            continue
        if lk.multi:
            update_mine(mem, lk)
        for o in list(lk.objs):
            try:
                cur = read_val(mem, lk, o)
                if lk.multi and not (obj_ok(mem, lk, o) and sane(lk, cur)):
                    lk.objs.remove(o)          # stale memory: never write into it
                    continue
                if lk.scan and not obj_ok(mem, lk, o):
                    lk.objs.remove(o)          # found by scan: check it is still that object
                    continue
                if lk.maxsane is not None and not 0 <= cur <= lk.maxsane:
                    lk.objs.remove(o)
                    continue
                target, trigger = lk.fill, lk.trigger
                if lk.name == "nitro":
                    # the game does not show the charge capacity: refill only to the
                    # highest charge it reached by itself, never to a fixed 4
                    if o != lk.mine:
                        continue               # another vehicle's boost: never ours to write
                    if not mine_confirmed(lk):
                        if time.time() - lk.last_log > 30:
                            lk.last_log = time.time()
                            log("nitro: which one is yours is not known yet, use the boost once")
                        continue
                    observe_nitro(lk, cur)
                    target = nitro_capacity(lk)
                    if target is not None:
                        trigger = target       # always full: any shortfall is refilled at once
                    else:
                        if time.time() - lk.last_log > 30:
                            lk.last_log = time.time()
                            log("nitro: capacity unknown, wait for the nitro to recharge once")
                        continue
                if lk.name in AMMO_NAMES:
                    if not ammo_owned(lk.name, cur):
                        continue               # a weapon the player does not have yet
                    target = trigger = ammo_bag_target(mem, lk.name)
                if (lk.min_val <= cur or o == lk.mine) and cur < trigger:
                    mem.write(o + lk.off, struct.pack(lk.fmt, float(target) if lk.fmt == "<f" else target))
                    if not once and time.time() - lk.last_log > 5:
                        lk.last_log = time.time()
                        log(f"{lk.name}: {cur:.4g} -> {target}")
                if once:
                    print(f"{lk.name} at {o + lk.off:#x} value {cur}")
            except (OSError, struct.error):
                lk.objs.remove(o)

# Scrap: stat record {hash 0x61B297C4 at +0, type 0x44 at +8, float at +0xC}, found by a
# read-only scan (no tracing). Not in LOCKS: only mm-fill scrap[=N] touches it, and it adds.
SCRAP = Lock("scrap", "", "rdi", 0xC, 0.0, {0: 0x61B297C4, 8: 0x44}, scan=True)
SCRAP_ADD, SCRAP_MAX = 5000.0, 999999.0

# Griffa tokens and Legend rank (build 76814792:5628a448 only). A global pointer leads to the
# player's state object: the token count is a u32 at +0x128 and the Legend rank (0..10, 10 is the
# highest, "Guerreiro da Estrada") a u32 at +0x134. The Griffa trade screen shows balance = tokens
# minus what was spent in this visit and will not close above 0, so tokens the skills cannot take
# stay stuck: take them off with tokens=-N. The rank decides how many skill slots are open.
STATE_PTR, TOKENS_OFF, RANK_OFF = 0x1417FE7E0, 0x128, 0x134
TOKENS_MAX, TOKENS_SANE, RANK_MAX = 999, 100000, 10

def griffa_field(mem, off, sane):
    """(address, value) of a field of the state object; OSError when the object or the value is not believable."""
    obj = ptr(mem, STATE_PTR)
    if not 0x10000 < obj < 0x7FFFFFFFFFFF:
        raise OSError("not found")
    value = read_struct(mem, obj + off, "<I")
    if value > sane:
        raise OSError(f"the stored value ({value}) is not believable, nothing written")
    return obj + off, value

# The trade screen keeps the balance it shows (tokens minus what was spent in this visit) in several
# UI text widgets: {0x00640064, 0x04000000, float, 0, 0}. The same widget class shows other numbers
# elsewhere, so the balance is the whole number from 1 to the counter that the most widgets show.
WIDGET_HEAD = struct.pack("<II", 0x00640064, 0x04000000)

def griffa_balance(pid, mem, counter):
    """The balance on the open trade screen, or None when no number stands out (two copies at least, no tie)."""
    seen = {}
    step = 1 << 24
    for lo, hi, perms in BACKEND.regions(pid):
        if "rw" not in perms:
            continue
        lo, hi = max(lo, SCAN_LO), min(hi, SCAN_HI)
        for start in range(lo, hi, step):
            try:
                data = mem.read(start, min(step + 32, hi - start))
            except OSError:
                break
            i = data.find(WIDGET_HEAD)
            while i != -1 and i < step:
                if i % 4 == 0 and i + 20 <= len(data) and struct.unpack_from("<II", data, i + 12) == (0, 0):
                    value = struct.unpack_from("<f", data, i + 8)[0]
                    if value == value and value == int(value) and 1 <= value <= counter:
                        seen[int(value)] = seen.get(int(value), 0) + 1
                i = data.find(WIDGET_HEAD, i + 1)
    ranked = sorted(seen.items(), key=lambda kv: -kv[1])
    if not ranked or ranked[0][1] < 2 or (len(ranked) > 1 and ranked[1][1] == ranked[0][1]):
        return None
    return ranked[0][0]

def griffa_tokens_line(pid, mem, raw):
    """tokens=N adds, tokens=-N removes, tokens=clear sets 0, tokens=settle takes the trade-screen balance off
    (kept between 0 and TOKENS_MAX)."""
    usage = "tokens: give an amount: tokens=50 adds, tokens=-20 removes, tokens=clear sets 0, tokens=settle"
    text = (raw or "").strip().lower()
    if text == "settle":
        try:
            addr, before = griffa_field(mem, TOKENS_OFF, TOKENS_SANE)
            balance = griffa_balance(pid, mem, before)
            if balance is None:
                return "tokens: balance not found (open the Griffa trade with a balance left, then try again)"
            mem.write(addr, struct.pack("<I", before - balance))
        except (OSError, struct.error) as exc:
            return f"tokens: {exc}" if "believable" in str(exc) else "tokens: not found (load a save first), try again"
        return f"tokens: settled, balance {balance} on screen: {before} -> {before - balance}"
    if text == "clear":
        delta = None
    else:
        try:
            delta = int(text)
        except ValueError:
            return usage
        if abs(delta) > 1_000_000:
            return usage
    try:
        addr, before = griffa_field(mem, TOKENS_OFF, TOKENS_SANE)
        new = 0 if delta is None else max(0, min(TOKENS_MAX, before + delta))
        mem.write(addr, struct.pack("<I", new))
    except (OSError, struct.error) as exc:
        return f"tokens: {exc}" if "believable" in str(exc) else "tokens: not found (load a save first), try again"
    return f"tokens: {before} -> {new}" + (" (limit)" if new == TOKENS_MAX and delta else "")

def griffa_rank_line(pid, mem, raw):
    """rank=N sets the Legend rank, rank=max sets the highest (10)."""
    usage = f"rank: give a number from 0 to {RANK_MAX}, or rank=max"
    text = (raw or "").strip().lower()
    try:
        new = RANK_MAX if text == "max" else int(text)
    except ValueError:
        return usage
    if not 0 <= new <= RANK_MAX:
        return usage
    try:
        addr, before = griffa_field(mem, RANK_OFF, RANK_MAX)
        mem.write(addr, struct.pack("<I", new))
    except (OSError, struct.error) as exc:
        return f"rank: {exc}" if "believable" in str(exc) else "rank: not found (load a save first), try again"
    return f"rank: {before} -> {new}"

# Godmode: "mov [r11+0E9],al" is preceded by "movzx eax,byte [rip+disp]"; that global byte
# is copied into the character's invulnerable flag. on = 1, off = 0. It runs for every
# character, so enemies may become invulnerable too.
GOD_AOB = "41 88 83 E9 00 00 00"
god_instr = None
GOD = {"on": False, "last_log": 0.0, "synced": False}   # set by mm-fill god=on: re-armed when the game clears it, and the car is kept at 100

def set_god(on):
    """Godmode on its own; the jump is a separate mode. Godmode keeps the Max and the car
    indestructible, so the slow automatic health and car repair modes are switched off when it
    goes on."""
    GOD["on"] = bool(on)
    if on:
        for name in GOD_LOCKED:
            AUTO.pop(name, None)
        HEAL["active"] = False
        CAR_REPAIR["active"] = False


def set_jump(on):
    """Jump mode on its own; a fresh capture state like a new run."""
    JUMP["on"] = bool(on)
    JUMP["mult"], JUMP["cur"], JUMP["next_try"] = JUMP_DEFAULT, None, 0.0


def god_flag_addr(pid, mem):
    """Address of the global godmode byte, decoded from the movzx that precedes the AOB."""
    global god_instr
    if god_instr is None:
        found = BACKEND.scan(pid, GOD_AOB)
        if not found:
            raise OSError("godmode instruction not found")
        god_instr = found[0]
    code = mem.read(god_instr - 7, 7)
    if code[:3] != b"\x0f\xb6\x05":
        god_instr = None
        raise OSError("unexpected code before the godmode write")
    return god_instr + struct.unpack("<i", code[3:])[0]

# Player position: the call "mov rax,[rcx]; call [rax+20]" gets the object in rcx; a chain of
# pointers leads to a physics struct where X, Z (height) and Y are consecutive floats.
POS = Lock("pos", "48 8B 01 FF 50 20 48 ?? ?? 48 ?? ?? E8", "rcx", 0, 0.0, {}, fresh=True)
POS_CHAIN, POS_OFF = (0x460, 0xB0, 0x30, 0x1D8, 0x1C0), 0x150 + 0x70
UP_DEFAULT, UP_MAX = 10.0, 100.0
LIFT_RISE, LIFT_DRIFT = 0.4, 6.0   # seconds to rise, metres of drift before giving up
LIFT = {"on": False, "addr": 0, "z0": 0.0, "target": 0.0, "start": 0.0, "until": 0.0, "last": None}

# Higher jump, only while jump mode is on (set_jump). The game does the whole jump (animation, gravity, landing); while it rises we
# push the body up by a few extra metres. A hold ("hover") was tried and dropped the player
# through the floor, so nothing here ever holds a height. Only on foot: a fast body is a car.
JUMP_BASE, JUMP_EFF = 0.64, 0.65     # measured: a normal jump rises 0.64 m; ~65% of a push sticks
JUMP_VEL_OFF, JUMP_START, JUMP_RAMP, JUMP_MAX_SPEED = 0x234, 2.5, 0.4, 10.0
JUMP_DEFAULT, JUMP_MIN, JUMP_MAXMULT = 4.0, 1.2, 6.0
JUMP = {"on": False, "mult": JUMP_DEFAULT, "rcx": None, "addr": None, "next_try": 0.0,
        "delay": 5.0, "check": 0.0, "cur": None, "last": -9.0, "prev": None}

def jump_extra(mult):
    return (mult - 1.0) * JUMP_BASE / JUMP_EFF

def jump_acquire(pid, mem):
    """Capture the Max's object once (main thread, short window); afterwards only read."""
    now = time.time()
    if now < JUMP["next_try"]:
        return
    POS.objs, POS.tids = [], {pid}
    try:
        run_window(pid, mem, [POS], secs=0.5)
    except OSError:
        pass
    if POS.objs:
        try:
            JUMP["addr"] = player_coords_addr(mem, POS.objs[0])
            JUMP["rcx"], JUMP["delay"] = POS.objs[0], 5.0
            JUMP["next_try"] = now
            return
        except OSError:
            pass
    JUMP["delay"] = min(JUMP["delay"] * 2, 30.0)    # menus and loads: look again later
    JUMP["next_try"] = now + JUMP["delay"]

def jump_step(mem, now=None):
    if not JUMP["on"] or JUMP["addr"] is None:
        return
    now = time.time() if now is None else now
    try:
        if now - JUMP["check"] > 1.0:                # the chain still leads to the same place?
            JUMP["check"] = now
            JUMP["addr"] = player_coords_addr(mem, JUMP["rcx"])
        addr = JUMP["addr"]
        x, z, y = read_xzy(mem, addr)
        v = read_struct(mem, addr - POS_OFF + JUMP_VEL_OFF, "<f")
        if not -80 < v < 80 or abs(z) > 5000:
            raise OSError("not the Max")
    except (OSError, struct.error):
        JUMP["addr"], JUMP["cur"], JUMP["prev"] = None, None, None
        return
    prev, JUMP["prev"] = JUMP["prev"], (now, x, y)
    speed = 0.0
    if prev and 0 < now - prev[0] < 0.5:
        speed = ((x - prev[1]) ** 2 + (y - prev[2]) ** 2) ** 0.5 / (now - prev[0])
    cur = JUMP["cur"]
    if cur is None and v > JUMP_START and now - JUMP["last"] > 0.8 and speed < JUMP_MAX_SPEED:
        cur = JUMP["cur"] = {"start": now, "given": 0.0}
        JUMP["last"] = now
    if cur is not None:
        frac = min(1.0, (now - cur["start"]) / JUMP_RAMP)
        step = jump_extra(JUMP["mult"]) * frac - cur["given"]
        if step > 0:
            mem.write(addr + 4, struct.pack("<f", z + step))
            cur["given"] += step
        if frac >= 1.0:
            JUMP["cur"] = None

def lift_step(mem, now=None):
    """Rise smoothly to the target height, hold it until "until", then let go. Only Z is
    written. Gives up at once if the real height drifts from what we set (death, load, a
    scripted move) or if the position stops looking like the Max."""
    if not LIFT["on"]:
        return
    now = time.time() if now is None else now
    try:
        x, z, y = read_xzy(mem, LIFT["addr"])
        last = LIFT["last"]
        if last is not None and abs(z - last) > LIFT_DRIFT:
            LIFT["on"] = False
            log(f"up: the real height ({z:.1f}) left the expected value ({last:.1f}); released")
            return
        if now >= LIFT["until"]:
            mem.write(LIFT["addr"] + 4, struct.pack("<f", LIFT["target"]))     # land exactly on the target, then let go
            LIFT["on"] = False
            return
        frac = min(1.0, max(0.0, (now - LIFT["start"]) / LIFT_RISE))
        goal = LIFT["z0"] + (LIFT["target"] - LIFT["z0"]) * frac
        mem.write(LIFT["addr"] + 4, struct.pack("<f", goal))
        LIFT["last"] = goal
    except (OSError, struct.error):
        LIFT["on"] = False


def player_coords_addr(mem, rcx):
    """Address of X (then Z, then Y) for the object captured in rcx."""
    p = rcx
    for off in POS_CHAIN:
        p = ptr(mem, p + off)
        if not 0x10000 < p < 0x7FFFFFFFFFFF:
            raise OSError("bad pointer in the position chain")
    return p + POS_OFF

def read_xzy(mem, addr):
    x, z, y = struct.unpack("<3f", mem.read(addr, 12))
    if not all(abs(v) < 1e6 for v in (x, z, y)):   # also rejects nan
        raise OSError("not a position")
    return x, z, y

REQ_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "mm-guard")
REQ = os.path.join(REQ_DIR, "fill")
RES = os.path.join(REQ_DIR, "result")
PEAK_FILE = os.path.join(REQ_DIR, "health-peak")

def load_health_peak(path=None):
    """The biggest health seen survives a service restart (the bar cannot be read from the game)."""
    try:
        with open(path or PEAK_FILE) as f:
            v = float(f.read().strip())
        if 1000.0 <= v <= 4000.0:
            HEALTH_PEAK[0] = max(HEALTH_PEAK[0], v)
    except (OSError, ValueError):
        pass

def note_health(value, path=None):
    """Raise the remembered health peak (and keep it on disk) when value is a new high."""
    if value > HEALTH_PEAK[0]:
        HEALTH_PEAK[0] = value
        try:
            with open(path or PEAK_FILE, "w") as f:
                f.write(f"{value:.1f}\n")
        except OSError:
            pass
    return HEALTH_PEAK[0]

def set_health_peak(value, path=None):
    """Replace the remembered peak (up or down) and keep it on disk."""
    HEALTH_PEAK[0] = value
    try:
        with open(path or PEAK_FILE, "w") as f:
            f.write(f"{value:.1f}\n")
    except OSError:
        pass

PROBE_WAIT = [0.1, 8]   # health probe: seconds between looks, and how many looks

def calibrate_health(mem, lk, obj):
    """Learn the real health max: write a value far above it and see where the game cuts it.

    The bar cannot be read, but the game clamps the health to it within a tick. The Max's own
    value is put back right after, so nothing visible changes. Returns the max, or None when
    there was no clean reading (no clamp seen, or the health moved on its own meanwhile)."""
    try:
        cur = read_val(mem, lk, obj)
        if not obj_ok(mem, lk, obj) or not 1.0 <= cur <= lk.maxsane:
            return None
        probe = lk.maxsane
        mem.write(obj + lk.off, struct.pack(lk.fmt, probe))
        got = probe
        try:
            for _ in range(PROBE_WAIT[1]):
                time.sleep(PROBE_WAIT[0])
                got = read_val(mem, lk, obj)
                if got < probe - 0.5:
                    break
        finally:
            mem.write(obj + lk.off, struct.pack(lk.fmt, min(cur, got)))
    except (OSError, struct.error):
        return None
    if got >= probe - 0.5 or got < cur - 0.5 or got < 1.0:
        return None
    if abs(got - HEALTH_PEAK[0]) > 0.5:
        log(f"health: max is {got:.0f} (was {HEALTH_PEAK[0]:.0f})")
    set_health_peak(got)
    return got

CAR_FULL = 100.0
# Game builds the byte patterns and ids were checked on: "size:PE timestamp" of MadMax.exe.
SUPPORTED_BUILDS = {"76814792:5628a448"}
AMMO_NEXT = [0.0]   # status: next time it may scan for the ammo table
BUILD_CACHE = {}   # pid -> build id, so status does not reopen the exe every second
AMMO_MAX = {"shotgun": 99, "rifle": 99, "thunder": 99}   # refill target for bag plus magazine; the game does not clamp the bag
AMMO_CEILING = 999   # no bag holds more than this; anything above is stale memory
AMMO_NAMES = ("rifle", "shotgun", "thunder")   # shown together as "ammo" in status
LAST_RESULT = None   # text of the last fill response; status reports it and never sets it

EXTRA = ["scrap", "tokens", "rank", "god", "fury", "up", "pos"]   # not part of "all"; scrap=20000 tokens=50 rank=max god=on fury=on up=10
EVERY = [lk.name for lk in LOCKS if lk.name not in EXTRA] + ["car"]

def parse_request(names):
    """Split request tokens into opts, plain names and the wanted list."""
    opts, plain = {}, []
    for tok in names:
        name, _, value = tok.partition("=")
        plain.append(name)
        if value:
            opts[name] = value
    want = list(EVERY) if not plain or "all" in plain else list(plain)
    if "all" in plain:
        want += [n for n in plain if n in EXTRA]
    return opts, plain, want

# Map markers, for the build 76814792:5628a448 only (see spikes/map-markers/SPIKE.md). The game
# keeps its map icons in one array behind a global pointer: elements of 0xD0 bytes that start with
# the CGameMapIcon vtable, with the icon type in the byte at +0x60 and the visible flag in bit 1 of
# the byte at +0xC9 (only when the byte at +0xC8 is 0). Plain reads and writes, no tracing.
MAP_MANAGER, MAP_VTABLE, MAP_STRIDE, MAP_MAX = 0x1417F7F20, 0x1412637A0, 0xD0, 20000
MAP_TYPE, MAP_OVERRIDE, MAP_FLAGS = 0x60, 0xC8, 0xC9
MAP_CATEGORIES = {                                          # name -> icon types
    "scarecrow": (0x09,), "deathrun": (0x4A, 0x48, 0x4B, 0x4C), "dig": (0x3E,),
    "legend": (0x02,), "sniper": (0x04,), "treasure": (0x05,), "intel": (0x06,),
    "digencounter": (0x07,), "minefield": (0x43,), "campcleared": (0x2F, 0x30, 0x31, 0x3D),
    "encounter": (0x17,),
}
def map_types(name):
    """Icon types of a category name, or of a raw probe name like "t1b" (type 0x1b); () when unknown."""
    if name in MAP_CATEGORIES:
        return MAP_CATEGORIES[name]
    m = re.fullmatch(r"t([0-9a-f]{2})", name)
    return (int(m.group(1), 16),) if m else ()

MAP = {"hidden": set(), "held": {}, "next": 0.0, "file": os.path.join(REQ_DIR, "map-held.json"), "pid": None, "loaded": None}            # held: element address -> flags before we hid it

def map_elements(mem):
    """(address, type, flags) of every map icon that passes the checks; [] when the array is not there."""
    try:
        manager, = struct.unpack("<Q", mem.read(MAP_MANAGER, 8))
        base, count = struct.unpack("<QI", mem.read(manager, 12))
        if not 0 < count <= MAP_MAX:
            return []
        raw = mem.read(base, MAP_STRIDE * count)
    except (OSError, struct.error):
        return []
    found = []
    for i in range(count):
        e = raw[i * MAP_STRIDE:(i + 1) * MAP_STRIDE]
        if struct.unpack_from("<Q", e, 0)[0] == MAP_VTABLE and e[MAP_OVERRIDE] == 0:
            found.append((base + i * MAP_STRIDE, e[MAP_TYPE], e[MAP_FLAGS]))
    return found

def map_save():
    """Keep the held flags on disk: a service restart must still be able to show what it hid."""
    path = MAP["file"]
    if not path or MAP["pid"] is None:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump({"pid": MAP["pid"], "held": {hex(a): v for a, v in MAP["held"].items()}}, fh)
        os.replace(tmp, path)
    except OSError:
        pass

def map_load(pid):
    """Take back the flags a previous service process held for this same game process."""
    MAP["pid"], MAP["loaded"] = pid, pid
    path = MAP["file"]
    if not path:
        return
    try:
        with open(path) as fh:
            data = json.load(fh)
        if data.get("pid") == pid:
            for a, v in data["held"].items():
                MAP["held"].setdefault(int(a, 16), int(v))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass

def map_apply(mem):
    """Hide every revealed marker of the hidden types and show again what we hid of the others.

    Markers the game has not revealed stay as they are. Returns how many markers it hid now.
    """
    elements = {a: (t, f) for a, t, f in map_elements(mem)}
    types = {t for c in MAP["hidden"] for t in map_types(c)}
    hid = 0
    try:
        for addr, (typ, flags) in elements.items():
            if typ in types and flags & 2:
                MAP["held"].setdefault(addr, flags)          # the first original wins
                mem.write(addr + MAP_FLAGS, bytes([flags & 0xFD]))
                hid += 1
        for addr, original in list(MAP["held"].items()):
            info = elements.get(addr)
            if info is None:
                del MAP["held"][addr]                        # the memory was reused: forget it
            elif info[0] not in types:
                mem.write(addr + MAP_FLAGS, bytes([(info[1] & 0xFD) | (original & 2)]))
                del MAP["held"][addr]
    except OSError:
        pass
    map_save()
    return hid

def map_step(pid, mem):
    """Reapply the hidden types about once a second: the game shows markers again as it reveals them."""
    now = time.time()
    if now < MAP["next"]:
        return
    if MAP["loaded"] != pid and game_build(pid) in SUPPORTED_BUILDS:
        map_load(pid)
    if not (MAP["hidden"] or MAP["held"]):
        return
    MAP["next"] = now + 1.0
    if game_build(pid) in SUPPORTED_BUILDS:
        map_apply(mem)

def status_lock_value(lk, mem, maxv):
    """First known object of lk passing every check, as a {value, max} pair.

    A multi lock (nitro) has idle objects of other vehicles at 0: the highest wins.
    """
    best = None
    first = [lk.mine] if lk.multi and lk.mine is not None else []
    for o in first + [o for o in lk.objs if o != lk.mine]:
        try:
            if not obj_ok(mem, lk, o):
                continue
            v = read_val(mem, lk, o)
            if not sane(lk, v):
                continue
            if lk.maxsane is not None and not 0 <= v <= lk.maxsane:
                continue
            if not 0 <= v <= maxv:
                continue
            if not lk.multi:
                return {"value": v, "max": maxv}
            if best is None or v > best["value"]:
                best = {"value": v, "max": maxv}
        except (OSError, struct.error):
            continue
    return best

AMMO_IDS = {"shotgun": 0xA83A99C8, "thunder": 0xDE7296A9, "rifle": 0x33F90C70}
AMMO_TABLE = (("shotgun", 0x0), ("thunder", 0x8), ("rifle", 0x18))   # entry offsets in the table

def scan_ammo_ids(pid, mem):
    """{weapon: [addresses of its id]} in one pass over the game heap (plain reads)."""
    needles = {n: struct.pack("<I", AMMO_IDS[n]) for n in AMMO_NAMES}
    found = find_words(pid, mem, list(needles.values()), 4)
    return {n: found[needle] for n, needle in needles.items()}

def ammo_hits(pid, mem, box):
    """The id hits of this status call: one pass, shared by the table and the weapon objects."""
    if box is None:
        return scan_ammo_ids(pid, mem)
    if "hits" not in box:
        box["hits"] = scan_ammo_ids(pid, mem)
    return box["hits"]

def scan_ammo_table(pid, mem, box=None):
    """Find the live ammo table by its neighbours, with plain reads (never traced).

    The table keeps 8-byte entries {id, u16 count, u16 flag = 1}: shotgun, thunderpoon,
    one unknown, rifle. Copies of it that hold only zeros are not the live one.
    Returns {weapon: entry address} or {}.
    """
    best, best_sum = {}, 0
    for addr in ammo_hits(pid, mem, box)["shotgun"]:
        try:
            raw = mem.read(addr, 0x20)
        except OSError:
            continue
        entries = [struct.unpack_from("<IHH", raw, k) for k in range(0, 0x20, 8)]
        ok = (entries[1][0] == AMMO_IDS["thunder"] and entries[3][0] == AMMO_IDS["rifle"]
              and all(e[2] == 1 for e in entries))
        total = sum(e[1] for e in entries)
        if ok and 0 < total < 5000 and total > best_sum:
            best_sum = total
            best = {name: addr + off for name, off in AMMO_TABLE}
    return best

# Each weapon the player owns has an object W with the shells in the weapon (u32 at +0x370) and a
# pointer at +0x3e0 to its data D, which holds the weapon id (u32 at +0x30c) and the magazine
# size (float at +0x2c8). The HUD only copies these numbers, for the weapon in hand. Found by
# plain reads from the id, so no weapon has to be equipped. The Thunderpoon has no such object.
WEAPON_LOADED, WEAPON_DATA, DATA_ID, DATA_CAP = 0x370, 0x3E0, 0x30C, 0x2C8
WEAPON_NEAR = 8 << 20                             # how far from D the object W is searched
AMMO_OBJ = {"pid": None, "objs": {}, "next_scan": 0.0}     # objs: weapon -> (W, D)

def weapon_state(mem, name, obj):
    """(loaded, cap) while obj is still the object of that weapon, else None."""
    w, d = obj
    try:
        loaded, = struct.unpack("<I", mem.read(w + WEAPON_LOADED, 4))
        pointer, = struct.unpack("<Q", mem.read(w + WEAPON_DATA, 8))
        ident, = struct.unpack("<I", mem.read(d + DATA_ID, 4))
        cap, = struct.unpack("<f", mem.read(d + DATA_CAP, 4))
    except (OSError, struct.error):
        return None
    if pointer != d or ident != AMMO_IDS[name] or not 1 <= cap <= 20 or cap != int(cap):
        return None
    return (loaded, int(cap)) if loaded <= cap else None

def find_words(pid, mem, needles, align):
    """{needle: [addresses]} of every aligned occurrence in the game heap (plain reads)."""
    found = {n: [] for n in needles}
    for lo, hi, perms in BACKEND.regions(pid):
        if "rw" not in perms:
            continue
        lo, hi = max(lo, SCAN_LO), min(hi, SCAN_HI)
        for start in range(lo, hi, 1 << 24):
            try:
                data = mem.read(start, min(1 << 24, hi - start))
            except OSError:
                break
            for needle in needles:
                i = data.find(needle)
                while i != -1:
                    if (start + i) % align == 0:
                        found[needle].append(start + i)
                    i = data.find(needle, i + 1)
    return found

def find_near(pid, mem, needle, center, span):
    """Aligned addresses of an 8-byte needle within span bytes of center (plain reads)."""
    found = []
    lo_w, hi_w = max(center - span, SCAN_LO), min(center + span, SCAN_HI)
    for lo, hi, perms in BACKEND.regions(pid):
        if "rw" not in perms:
            continue
        lo, hi = max(lo, lo_w), min(hi, hi_w)
        for start in range(lo, hi, 1 << 24):
            try:
                data = mem.read(start, min(1 << 24, hi - start))
            except OSError:
                break
            i = data.find(needle)
            while i != -1:
                if (start + i) % 8 == 0:
                    found.append(start + i)
                i = data.find(needle, i + 1)
    return found

def scan_weapon_objects(pid, mem, box=None):
    """{weapon: (W, D)} for the weapons whose object is found once and without doubt.

    W sits close to D in the heap (a few KB to a few MB apart), so the pointer to D is only
    searched near D instead of over the whole heap.
    """
    hits = ammo_hits(pid, mem, box)
    datas = {}                                        # D -> weapon
    for name, addrs in hits.items():
        for addr in addrs:
            d = addr - DATA_ID
            try:
                cap, = struct.unpack("<f", mem.read(d + DATA_CAP, 4))
            except (OSError, struct.error):
                continue
            if d > 0 and 1 <= cap <= 20 and cap == int(cap):
                datas[d] = name
    cands = {}
    for d, name in datas.items():
        for x in find_near(pid, mem, struct.pack("<Q", d), d, WEAPON_NEAR):
            w = x - WEAPON_DATA
            if w > 0 and weapon_state(mem, name, (w, d)) is not None:
                cands.setdefault(name, []).append((w, d))
    return {name: objs[0] for name, objs in cands.items() if len(objs) == 1}

def update_ammo_objects(pid, mem, ammo, fresh=False, box=None):
    """Add loaded and cap to the weapons whose object is known; look for it when it is not."""
    state = AMMO_OBJ
    if state["pid"] != pid:
        state.update(pid=pid, objs={}, next_scan=0.0)
    if not ammo:
        return
    for name in [n for n, o in state["objs"].items() if weapon_state(mem, n, o) is None]:
        del state["objs"][name]                       # freed or reused: look again
    missing = [n for n in ammo if n not in state["objs"] and n in AMMO_IDS]
    if missing and (fresh or time.time() >= state["next_scan"]):
        state["next_scan"] = time.time() + 120        # plain reads only; the Thunderpoon never shows up, so retry slowly
        state["objs"].update(scan_weapon_objects(pid, mem, box))
    for name, obj in state["objs"].items():
        got = weapon_state(mem, name, obj)
        if got is not None and name in ammo:
            ammo[name]["loaded"], ammo[name]["cap"] = got
            ammo[name]["max"] = AMMO_MAX[name] - got[0]       # bag target: loaded shells make up the rest

def ammo_bag_target(mem, name):
    """What to write in the bag so that bag plus what is loaded right now make the total target
    (99): 99 minus the shells in the weapon when its object is known, else the whole 99. It
    follows every shot, so the total stays at 99."""
    obj = AMMO_OBJ["objs"].get(name)
    got = weapon_state(mem, name, obj) if obj else None
    return AMMO_MAX[name] - got[0] if got else AMMO_MAX[name]

def find_ammo(pid, mem, box=None):
    """Give the ammo locks the objects of the live table when they have none."""
    found = scan_ammo_table(pid, mem, box)
    for lk in (x for x in LOCKS if x.name in AMMO_NAMES):
        if lk.name in found and found[lk.name] not in lk.objs:
            if lk.name == "shotgun":
                AMMO_SEEN["names"].clear()                # another table: another game or save
            lk.objs = [found[lk.name]]

def game_build(pid):
    """Build id of the running game, cached per pid; logs once when unverified."""
    if pid not in BUILD_CACHE:
        BUILD_CACHE.clear()
        BUILD_CACHE[pid] = BACKEND.game_build(pid)
        if BUILD_CACHE[pid] and BUILD_CACHE[pid] not in SUPPORTED_BUILDS:
            log(f"game: build {BUILD_CACHE[pid]} not verified; readings may fail")
    return BUILD_CACHE[pid]

AMMO_SEEN = {"names": set()}      # weapons that held shells since the table was found

def ammo_owned(name, shells):
    """True for the shotgun, and for a weapon that has held shells since this table was found.

    A new game lists every weapon in the table with zero; filling those would hand the player
    a weapon they do not have yet. A spent weapon stays owned: it was seen with shells once.
    """
    if shells > 0:
        AMMO_SEEN["names"].add(name)
    return name == "shotgun" or name in AMMO_SEEN["names"]

def read_ammo(mem, pid):
    """{weapon: {value, max}} for the ammo locks that read a sane count now."""
    ammo = {}
    for lk in (x for x in LOCKS if x.name in AMMO_NAMES):
        v = status_lock_value(lk, mem, float(AMMO_CEILING))
        if v is not None:
            ammo[lk.name] = {"value": int(v["value"]), "max": int(lk.fill)}
    return ammo

def owned_ammo(ammo):
    """Keep the weapons the player has (see ammo_owned); a new game starts with the shotgun only."""
    return {n: a for n, a in ammo.items()
            if ammo_owned(n, a["value"] + a.get("loaded", 0))}

def status_payload(pid, mem, fresh=False):
    """JSON-serializable status: service, game, modes and live values, read-only."""
    running = mem is not None
    values = {}
    box = {}                                  # the id pass of this call, shared by the ammo scans
    if running:
        if fresh:
            # the window refresh button: look for every scannable object right now
            # (plain reads only; capture-only items such as water and ammo stay as they are)
            for lk in LOCKS:
                if lk.scan:
                    rescan(pid, mem, lk)
            hp = next(x for x in LOCKS if x.name == "health")
            for o in hp.objs:              # reload: the bar may belong to another save now
                if calibrate_health(mem, hp, o) is not None:
                    break
            SCRAP.next_try = 0.0
            find_ammo(pid, mem, box)
        elif not any(x.objs for x in LOCKS if x.name in AMMO_NAMES) and time.time() >= AMMO_NEXT[0]:
            AMMO_NEXT[0] = time.time() + 30          # plain reads only; retry at most every 30 s
            find_ammo(pid, mem, box)
        fuel = next(x for x in LOCKS if x.name == "fuel")
        if not fuel.objs and time.time() >= fuel.next_look:
            # plain reads only (no tracing); retry at most every 30 s
            fuel.next_look = time.time() + 30
            fuel.objs = [o for o in scan_objects(pid, mem, fuel)
                         if sane(fuel, read_val(mem, fuel, o))]
        for name, maxv in (("health", 1000.0), ("nitro", 4.0), ("water", 1000.0),
                           ("fuel", fuel.fill * 2)):
            if name == "health":
                maxv = next(x for x in LOCKS if x.name == name).maxsane
            v = status_lock_value(next(x for x in LOCKS if x.name == name), mem, maxv)
            if v is not None:
                if name == "health":
                    v["max"] = note_health(v["value"])
                elif name == "fuel":
                    fuel.full = max(fuel.full, v["value"])
                    v["max"] = fuel.full
                elif name == "nitro":
                    # Charges grow with upgrades (3 on this save, not the 4 we write): the max is
                    # the highest whole charge the player's own object reached. Until that object
                    # is known (the boost was never seen used) nothing is proven: show the charge.
                    nitro = next(x for x in LOCKS if x.name == "nitro")
                    update_mine(mem, nitro)
                    if mine_confirmed(nitro):
                        try:
                            v["value"] = read_val(mem, nitro, nitro.mine)
                        except (OSError, struct.error):
                            pass
                        v["max"] = float(max(1, int(nitro.peak + 1e-6)))
                    else:
                        v["max"] = float(max(1, math.ceil(v["value"] - 1e-6)))
                values[name] = v
        ammo = read_ammo(mem, pid)
        if not ammo and not fresh and time.time() >= AMMO_NEXT[0]:
            # the table we knew is gone (a new game or another save): look for the live one again
            AMMO_NEXT[0] = time.time() + 30
            find_ammo(pid, mem, box)
            ammo = read_ammo(mem, pid)
        update_ammo_objects(pid, mem, ammo, fresh, box)
        ammo = owned_ammo(ammo)
        if ammo:
            values["ammo"] = ammo
        try:
            addr = car_addr(mem)
            v = read_struct(mem, addr, "<f")
            if 0 <= v <= CAR_FULL:
                values["car"] = {"value": v, "max": CAR_FULL}
        except (OSError, struct.error):
            pass
        if not SCRAP.objs and time.time() >= SCRAP.next_try:
            # plain reads only (no tracing); retry at most every 30 s
            SCRAP.next_try = time.time() + 30
            SCRAP.objs = scan_objects(pid, mem, SCRAP)
        for attempt in range(2):
            for o in list(SCRAP.objs):
                try:
                    if not obj_ok(mem, SCRAP, o):
                        continue
                    v = read_val(mem, SCRAP, o)
                    if 0 <= v <= SCRAP_MAX:
                        values["scrap"] = {"value": v, "max": SCRAP_MAX}
                        break
                except (OSError, struct.error):
                    continue
            if "scrap" in values or attempt or time.time() < SCRAP.next_try:
                break
            # the objects we knew are gone (another save was loaded): look again, backing off
            SCRAP.next_try = time.time() + 30
            SCRAP.objs = scan_objects(pid, mem, SCRAP)
    build = game_build(pid) if running else None
    payload = {"service": "active",
               "game": {"running": running, "pid": pid if running else None,
                        "build": build,
                        "supported": build in SUPPORTED_BUILDS if build else None},
               "modes": {"god": GOD["on"], "jump": JUMP["on"], "fury": FURY["on"], "harpoon": HARPOON["on"],
                         "hidden": sorted(MAP["hidden"]),
                         "auto": sorted(AUTO)},
               "values": values}
    if LAST_RESULT is not None:
        payload["last_result"] = LAST_RESULT
    return payload

def write_response(lines):
    """Log a fill response, remember it for status and write the result file."""
    global LAST_RESULT
    LAST_RESULT = "\n".join(lines)
    log("mm-fill: " + "; ".join(lines))
    with open(RES, "w") as f:
        f.write("\n".join(lines) + "\n")

def serve_fill(pid, mem):
    """Handle a request written by mm-fill: top the named resources up to full now."""
    if not os.path.exists(REQ):
        return
    try:
        with open(REQ) as f:
            names = f.read().split()
        os.remove(REQ)
    except OSError:
        return
    opts, plain, want = parse_request(names)
    if "status" in plain:
        # plain status is cheap (known addresses only); status=fresh also scans, still read-only
        with open(RES, "w") as f:
            f.write(json.dumps(status_payload(pid, mem, opts.get("status") == "fresh")) + "\n")
        return
    if mem is None:
        write_response(["game closed: open the game and try again"])
        return
    notes = []
    mode = opts.get("fury", "").lower()
    if "fury" in want and mode in ("on", "off"):
        FURY["on"], FURY["next"] = mode == "on", 0.0
        if mode == "off":
            want.remove("fury")               # nothing to fill, just stop holding it
            notes.append("fury: continuous mode off")
        else:
            notes.append("fury: continuous mode on (always full until fury=off)")
    if "auto" in plain:
        raw = opts.get("auto", "")
        valid = [lk.name for lk in LOCKS] + ["car", "heal"]
        picked = [n for n in raw.replace(",", " ").split()]
        dropped = GOD["on"] and any(n in GOD_LOCKED for n in picked)
        if dropped:
            picked = [n for n in picked if n not in GOD_LOCKED]
            notes.append("auto: car and heal are off while god mode is on")
        bad = [n for n in picked if n not in valid]
        if raw.lower() == "off":
            AUTO.clear()
            notes.append("auto: off")
        elif not picked and dropped:
            pass                               # only the health mode was asked for: nothing else to change
        elif not picked:
            notes.append(f"auto: give names (use: {' '.join(valid)} or auto=off)")
        elif bad:
            notes.append(f"auto: unknown name \"{bad[0]}\" (use: {' '.join(valid)} or auto=off)")
        else:
            AUTO.clear()
            AUTO.update((n, True) for n in picked)
            notes.append(f"auto: on for {' '.join(picked)}")
        want = [w for w in want if w != "auto"]
    if "hide" in plain:
        raw = opts.get("hide", "")
        names = raw.replace(",", " ").split()
        bad = [n for n in names if not map_types(n)]
        valid = " ".join(MAP_CATEGORIES) + " or tNN for a raw type"
        if game_build(pid) not in SUPPORTED_BUILDS:
            notes.append("hide: this game build is not verified, nothing changed")
        elif raw.lower() == "off":
            MAP["hidden"].clear()
            map_apply(mem)
            notes.append("hide: all shown")
        elif not names:
            notes.append(f"hide: give names (use: {valid} or hide=off)")
        elif bad:
            notes.append(f"hide: unknown name \"{bad[0]}\" (use: {valid} or hide=off)")
        else:
            MAP["hidden"] = set(names)
            notes.append(f"hide: {' '.join(sorted(MAP['hidden']))} ({map_apply(mem)} marker(s) hidden now)")
        want = [w for w in want if w != "hide"]
    locks = [lk for lk in LOCKS if lk.name in want]
    pend = [lk for lk in locks if needs_capture(mem, lk)]
    for lk in pend:
        if lk.scan:
            rescan(pid, mem, lk)
    pend = [lk for lk in pend if needs_capture(mem, lk)]
    for lk in pend:
        lk.guessed = True                     # a manual fill may trace every thread
    for i in range(0, len(pend), 4):
        try:
            run_window(pid, mem, pend[i:i + 4], secs=1.5)
        except OSError:
            pass
    lines = list(notes)
    for lk in locks:
        if lk.multi:
            update_mine(mem, lk)
        changes, unknown, not_owned = [], False, False
        for o in list(lk.objs):
            try:
                before = read_val(mem, lk, o)
                if lk.name == "nitro":
                    if o != lk.mine:
                        continue              # another vehicle's boost: never ours to write
                    if not mine_confirmed(lk):
                        unknown = True        # which object is the player's is not known yet
                        continue
                    observe_nitro(lk, before)
                if lk.multi and (not sane(lk, before) or (o != lk.mine and before == 0)):
                    continue                  # garbage, or idle object of another vehicle
                if lk.maxsane is not None and not 0 <= before <= lk.maxsane:
                    continue                  # not what we think it is
                if lk.scan and not obj_ok(mem, lk, o):
                    continue
                if lk.name in AMMO_NAMES and not ammo_owned(lk.name, before):
                    not_owned = True          # the table lists every weapon, owned or not
                    continue
                top = nitro_capacity(lk) if lk.name == "nitro" else lk.full
                if lk.name in AMMO_NAMES:
                    top = ammo_bag_target(mem, lk.name)
                if lk.name == "health":
                    calibrate_health(mem, lk, o)          # the bar is whatever the game clamps to
                    before = read_val(mem, lk, o)
                    top = max(top, note_health(before))   # Longevity raises the bar: fill to the biggest seen
                if top is None:
                    unknown = True            # the game has not shown the charge capacity yet
                    continue
                mem.write(o + lk.off, struct.pack(lk.fmt, top))
                changes.append((before, top))
            except (OSError, struct.error):
                lk.objs.remove(o)
        if unknown and not changes:
            lines.append("nitro: capacity unknown (use the boost once so I learn which one is yours, then try again)")
        elif not_owned and not changes:
            if sum(1 for x in locks if x.name in AMMO_NAMES) == 1:
                lines.append(f"{lk.name}: you do not have this weapon yet, skipped")
            # asked together with other weapons (ammo, all): skipped without a word
        elif not changes:
            lines.append(f"{lk.name}: not found ({lk.hint}), try again")
        for before, top in changes:
            lines.append(f"{lk.name}: already full ({before:g})" if before >= top
                         else f"{lk.name}: {before:.4g} -> {top:g}")
    if "car" in want:
        try:
            addr = car_addr(mem)
            before = read_struct(mem, addr, "<f")
            mem.write(addr, struct.pack("<f", CAR_FULL))
            lines.append(f"car: already full ({before:g})" if before >= CAR_FULL
                         else f"car: {before:.4g} -> {CAR_FULL:g}")
        except OSError:
            lines.append("car: not found (get in the car), try again")
    if "scrap" in want:
        try:
            raw = opts.get("scrap")
            amount = SCRAP_ADD if raw is None else float(raw.replace(",", "."))
            if not 0 < amount <= SCRAP_MAX:
                raise ValueError
        except ValueError:
            lines.append(f"scrap: give an amount from 1 to {SCRAP_MAX:g}, e.g. mm-fill scrap=20000")
        else:
            SCRAP.objs = [o for o in SCRAP.objs if obj_ok(mem, SCRAP, o)]
            if not SCRAP.objs:
                SCRAP.objs = scan_objects(pid, mem, SCRAP)
            if not SCRAP.objs:
                lines.append("scrap: not found (go back to the game, outside the menu), try again")
            else:
                o = SCRAP.objs[0]
                try:
                    before = read_val(mem, SCRAP, o)
                    if not 0 <= before <= SCRAP_MAX:
                        raise OSError("invalid value")
                    new = min(before + amount, SCRAP_MAX)
                    mem.write(o + SCRAP.off, struct.pack("<f", new))
                    lines.append(f"scrap: {before:g} -> {new:g}" + (" (limit)" if new == SCRAP_MAX else ""))
                except (OSError, struct.error):
                    SCRAP.objs = []
                    lines.append("scrap: record invalid right now, try again")
    for name, line_for in (("tokens", griffa_tokens_line), ("rank", griffa_rank_line)):
        if name in want:
            if game_build(pid) not in SUPPORTED_BUILDS:
                lines.append(f"{name}: this game build is not verified, nothing changed")
            else:
                lines.append(line_for(pid, mem, opts.get(name)))
    if "god" in want:
        state = opts.get("god", "").lower()
        wanted = {"on": 1, "1": 1, "off": 0, "0": 0}.get(state)
        try:
            flag = god_flag_addr(pid, mem)
            before = mem.read(flag, 1)[0]
            if before not in (0, 1):
                raise OSError("unexpected flag value")
            if wanted is None:
                set_god(before)
                lines.append(f"god: {'on' if before else 'off'} (use god=on or god=off)")
            else:
                mem.write(flag, bytes([wanted]))
                set_god(wanted)
                lines.append(f"god: {'on (Max and the car indestructible)' if wanted else 'off'}"
                             + (" (already)" if before == wanted else ""))
        except OSError:
            lines.append("god: godmode instruction not found (is the game open?)")
    if "jump" in plain:
        state = opts.get("jump", "").lower()
        wanted = {"on": 1, "1": 1, "off": 0, "0": 0}.get(state)
        if wanted is None:
            if state == "":
                lines.append(f"jump: {'on (4x jump)' if JUMP['on'] else 'off'} (use jump=on or jump=off)")
            else:
                lines.append("jump: use jump=on or jump=off")
        else:
            set_jump(wanted)
            lines.append(f"jump: {'on (4x jump)' if wanted else 'off'}")
        want = [w for w in want if w != "jump"]
    if "harpoon" in plain:
        state = opts.get("harpoon", "").lower()
        wanted = {"on": 1, "1": 1, "off": 0, "0": 0}.get(state)
        if wanted is None:
            if state == "":
                lines.append(f"harpoon: {'on (no reload wait)' if HARPOON['on'] else 'off'} (use harpoon=on or harpoon=off)")
            else:
                lines.append("harpoon: use harpoon=on or harpoon=off")
        elif wanted and game_build(pid) not in SUPPORTED_BUILDS:
            lines.append("harpoon: this game build is not verified, nothing changed")
        else:
            set_harpoon(wanted, mem)
            lines.append(f"harpoon: {'on (no reload wait)' if wanted else 'off'}")
        want = [w for w in want if w != "harpoon"]
    if "up" in want or "pos" in want:
        try:
            amount = 0.0
            if "up" in want:
                raw = opts.get("up")
                amount = UP_DEFAULT if raw is None else float(raw.replace(",", "."))
                if not 0 < amount <= UP_MAX:
                    raise ValueError
        except ValueError:
            lines.append(f"up: give a height from 1 to {UP_MAX:g} meters, e.g. mm-fill up=6")
        else:
            POS.objs, POS.tids = [], {pid}               # one short window, main thread only
            try:
                run_window(pid, mem, [POS], secs=1.5)
            except OSError:
                pass
            try:
                if not POS.objs:
                    raise OSError("no capture")
                addr = player_coords_addr(mem, POS.objs[0])
                x, z, y = read_xzy(mem, addr)
                if "up" in want:
                    now = time.time()
                    LIFT.update(on=True, addr=addr, z0=z, target=z + amount, start=now,
                                until=now + LIFT_RISE, last=None)
                    lines.append(f"up: height {z:.1f} -> {z + amount:.1f} in {LIFT_RISE:g} s (X {x:.0f}, Y {y:.0f})")
                else:
                    lines.append(f"pos: X {x:.1f}  Y {y:.1f}  height {z:.1f}")
            except OSError:
                lines.append("up: Max not found (go back to the game, outside the menu), try again")
    unknown = [n for n in want if n not in EVERY + EXTRA]
    lines += [f"{n}: unknown name (use: {' '.join(EVERY + EXTRA)} all)" for n in unknown]
    write_response(lines)

# Harpoon reload (build 76814792:5628a448 only). The game keeps the harpoon settings in one
# CStateContainerDataHarpoon object (vtable 0x14127F868); the reload time in seconds is the float
# at +0x1C4 (5.3 at the start). Writing 0 removes the wait: tested on the explosive harpoon. The
# value at +0x1C8 (3.7) is not tested and stays alone. Plain reads and writes, no tracing.
HARPOON_VTABLE, HARPOON_RELOAD, HARPOON_MAXSANE = 0x14127F868, 0x1C4, 60.0
HARPOON_DEFAULT = 5.3   # the time at the start of the game: given back when the object was already at 0
HARPOON_LOOK, HARPOON_GAP = 15.0, 1.0   # seconds between heap scans when the object is lost, and between checks
HARPOON_CHUNK, HARPOON_BUDGET = 8 << 20, 0.08   # one scan step reads chunks of this size, for about this many seconds
HARPOON = {"on": False, "obj": None, "orig": None, "next": 0.0, "scan": None}   # orig: the time to give back on "off"

def harpoon_ok(mem, obj):
    """The reload time of obj, when it is still the harpoon object and the value makes sense."""
    try:
        vt, = struct.unpack("<Q", mem.read(obj, 8))
        t, = struct.unpack("<f", mem.read(obj + HARPOON_RELOAD, 4))
    except (OSError, struct.error):
        return None
    return t if vt == HARPOON_VTABLE and 0.0 <= t <= HARPOON_MAXSANE else None

def set_harpoon(on, mem=None):
    """Mode on its own. Turning it off gives the original time back to the object we changed."""
    if not on and HARPOON["on"] and mem is not None and HARPOON["obj"] and HARPOON["orig"] is not None:
        if harpoon_ok(mem, HARPOON["obj"]) is not None:
            try:
                mem.write(HARPOON["obj"] + HARPOON_RELOAD, struct.pack("<f", HARPOON["orig"]))
            except OSError:
                pass
    HARPOON.update(on=bool(on), obj=None, orig=None, next=0.0, scan=None)

def stop_modes(mem):
    """Undo what the service changed in the game that no write keeps: a restart must not leave a mode half on."""
    set_harpoon(False, mem)

def harpoon_scan_step(pid, mem):
    """Look for the harpoon object a little at a time (about HARPOON_BUDGET seconds a call), so the
    service keeps answering the window while it searches. Returns the address once found; None
    while the search goes on (HARPOON["scan"] is set) or when the whole heap had nothing (it is None)."""
    scan = HARPOON["scan"]
    if scan is None:
        chunks = []
        for lo, hi, perms in BACKEND.regions(pid):
            if "rw" not in perms:
                continue
            lo, hi = max(lo, SCAN_LO), min(hi, SCAN_HI)
            chunks += [(a, min(HARPOON_CHUNK, hi - a)) for a in range(lo, hi, HARPOON_CHUNK)]
        scan = HARPOON["scan"] = {"chunks": chunks, "pos": 0}
    needle = struct.pack("<Q", HARPOON_VTABLE)
    deadline = time.monotonic() + HARPOON_BUDGET
    while scan["pos"] < len(scan["chunks"]):
        start, size = scan["chunks"][scan["pos"]]
        scan["pos"] += 1
        try:
            data = mem.read(start, size)
        except OSError:
            continue
        i = data.find(needle)
        while i != -1:
            if (start + i) % 8 == 0 and harpoon_ok(mem, start + i) is not None:
                HARPOON["scan"] = None
                return start + i
            i = data.find(needle, i + 1)
        if time.monotonic() >= deadline:
            return None
    HARPOON["scan"] = None
    return None

def harpoon_step(pid, mem):
    """Keep the reload time at 0: find the object by its vtable and write again when the game resets it."""
    now = time.time()
    if not HARPOON["on"] or now < HARPOON["next"]:
        return
    obj = HARPOON["obj"]
    if obj is not None and harpoon_ok(mem, obj) is None:
        obj = HARPOON["obj"] = None                       # the game made a new one (save loaded)
    if obj is None:
        addr = harpoon_scan_step(pid, mem)
        if addr is None:
            if HARPOON["scan"] is None:                   # the whole heap was read and nothing is there
                HARPOON["next"] = now + HARPOON_LOOK
            return                                        # else: keep going at the next turn of the loop
        obj, HARPOON["obj"], HARPOON["orig"] = addr, addr, None
        log(f"harpoon: found the reload time at {addr + HARPOON_RELOAD:#x}")
    t = harpoon_ok(mem, obj)
    if t == 0.0 and HARPOON["orig"] is None:
        HARPOON["orig"] = HARPOON_DEFAULT                 # found at 0: nothing to learn, "off" gives the default back
    if t is not None and t > 0.0:
        HARPOON["orig"] = t                               # the game's own time, or one an upgrade set
        try:
            mem.write(obj + HARPOON_RELOAD, struct.pack("<f", 0.0))
        except OSError:
            HARPOON["obj"] = None
    HARPOON["next"] = now + HARPOON_GAP

FURY = {"on": False, "next": 0.0}     # set by mm-fill fury=on: keep the bar full until fury=off
FURY_GAP, FURY_WINDOW = 2.0, 0.25     # the address has no fingerprint: re-confirm it this often

def fury_step(pid, mem):
    """Continuous fury: re-capture the address every FURY_GAP seconds (short window), and
    keep the bar at full in between. A missed capture leaves nothing to write into."""
    if not FURY["on"]:
        return
    lk = next(x for x in LOCKS if x.name == "fury")
    now = time.time()
    if now >= FURY["next"]:
        lk.objs = []
        FURY["next"] = now + FURY_GAP
        run_window(pid, mem, [lk], secs=FURY_WINDOW)
    for o in list(lk.objs):
        try:
            v = read_val(mem, lk, o)
            if not 0 <= v <= lk.maxsane:
                lk.objs.remove(o)             # no longer looks like the fury bar
            elif v < lk.full:
                mem.write(o + lk.off, struct.pack(lk.fmt, lk.full))
        except (OSError, struct.error):
            lk.objs.remove(o)

def god_sync(pid, mem):
    """After a restart: adopt the godmode state the game already has."""
    flag = god_flag_addr(pid, mem)
    value = mem.read(flag, 1)[0]
    if value in (0, 1):
        set_god(value)

def god_keep(pid, mem):
    """The game clears the godmode byte now and then (a cutscene, a mission, a load).
    While godmode is on, put it back at once. Returns true when it had to."""
    flag = god_flag_addr(pid, mem)
    if mem.read(flag, 1)[0] != 0:
        return False
    mem.write(flag, b"\x01")
    if time.time() - GOD["last_log"] > 5:
        GOD["last_log"] = time.time()
        log("god: the game turned godmode off, turned it back on")
    return True

def active_auto():
    """Godmode also keeps the Max's health from dying (the 5% rescue of the health lock)."""
    return set(AUTO) | {"health"} if GOD["on"] else set(AUTO)

def scan_auto():
    """What the service looks for in memory: the locks that write, plus the health object for the
    slow automatic health mode (which never goes through the health lock's refill)."""
    return active_auto() | {"health"} if "heal" in AUTO else active_auto()

def heal_step(mem, now=None):
    """Automatic health: below HEAL_START it gains HEAL_RATE a second until it is full. Off in
    godmode (godmode has its own rescue). A dead Max (0) is never revived."""
    now = time.time() if now is None else now
    lk = next(x for x in LOCKS if x.name == "health")
    heal = HEAL
    if "heal" not in AUTO or GOD["on"]:
        heal["active"] = False
        return
    for o in list(lk.objs):
        try:
            if not obj_ok(mem, lk, o):
                continue
            cur = read_val(mem, lk, o)
            full = note_health(cur) if 1.0 <= cur <= lk.maxsane else HEALTH_PEAK[0]
            scale = full / HEAL_FULL
            if not 1.0 <= cur < full or cur > lk.maxsane:
                heal["active"] = False
                return
            if not heal["active"]:
                if cur < HEAL_START * scale:
                    heal["active"], heal["last"] = True, now
                return
            dt = min(max(now - heal["last"], 0.0), 1.0)      # a menu or a load never jumps the health
            heal["last"] = now
            new = min(full, cur + HEAL_RATE * scale * dt)
            mem.write(o + lk.off, struct.pack(lk.fmt, new))
            heal["active"] = new < full
            return
        except (OSError, struct.error):
            continue

def car_step(mem, now=None):
    """Godmode keeps the car at 100: like the Max it cannot be destroyed. Without godmode the
    automatic repair is slow: once the car is below CAR_REPAIR_START it gains CAR_REPAIR_RATE
    percent a second until it is full. A destroyed car (0) is never revived."""
    now = time.time() if now is None else now
    addr = car_addr(mem)
    cur = read_struct(mem, addr, "<f")
    repair = CAR_REPAIR
    if GOD["on"]:
        repair["active"] = False
        if 0.0 < cur < CAR_FULL:
            mem.write(addr, struct.pack("<f", CAR_FULL))
    elif "car" in AUTO and 0.0 < cur < CAR_FULL:
        if not repair["active"]:
            if cur < CAR_REPAIR_START:
                repair["active"], repair["last"] = True, now
        else:
            dt = min(max(now - repair["last"], 0.0), 1.0)    # a menu or a load never jumps the car
            repair["last"] = now
            new = min(CAR_FULL, cur + CAR_REPAIR_RATE * dt)
            mem.write(addr, struct.pack("<f", new))
            repair["active"] = new < CAR_FULL
    else:
        repair["active"] = False
    return addr, cur

def reset_run_state():
    """Clear per-run capture state; AUTO survives because it is user configuration."""
    GOD["on"], GOD["synced"], FURY["on"], LIFT["on"] = False, False, False, False
    JUMP.update(on=False, rcx=None, addr=None, next_try=0.0, delay=5.0, cur=None, prev=None)
    HARPOON.update(on=False, obj=None, orig=None, next=0.0, scan=None)
    CAR_REPAIR.update(active=False, last=None)
    HEAL.update(active=False, last=None)
    MAP["held"].clear()
    AMMO_SEEN["names"].clear()
    MAP["loaded"] = None
    MAP["next"] = 0.0                        # the hidden types survive, like AUTO: the markers do not
    for lk in LOCKS:
        lk.target, lk.tids, lk.objs, lk.next_try, lk.delay = None, None, [], 0.0, BACK_MIN
        lk.next_scan, lk.scan_gap = 0.0, SCAN_GAP

def guard(pid, once):
    reset_run_state()
    last_window = 0.0
    os.makedirs(REQ_DIR, mode=0o700, exist_ok=True)
    load_health_peak()
    mem = BACKEND.attach(pid)
    try:
        while True:
            if not GOD["synced"] and not once:
                try:
                    god_sync(pid, mem)
                    GOD["synced"] = True
                except OSError:
                    pass                      # game still loading; try again next cycle
            if JUMP["on"] and not once and JUMP["addr"] is None:
                jump_acquire(pid, mem)
            if LIFT["on"] and not once:
                lift_step(mem)
            if FURY["on"] and not once:
                try:
                    fury_step(pid, mem)
                except OSError as e:
                    log(f"fury: window failed: {e}")
            if GOD["on"] and not once:
                try:
                    god_keep(pid, mem)
                except OSError:
                    pass                  # game loading; try again next cycle
            try:
                addr, cur = car_step(mem)
                if once:
                    print(f"car health {cur} at {addr:#x}")
            except OSError:
                pass                      # chain not valid right now (loading, menu)
            if not once:
                heal_step(mem)
            eff = scan_auto()
            now = time.time()
            for lk in LOCKS:
                if lk.scan and lk.name in eff and now >= lk.next_scan and needs_capture(mem, lk):
                    try:
                        rescan(pid, mem, lk)
                    except OSError as e:
                        log(f"scan failed: {e}")
            now = time.time()
            if now - last_window >= WINDOW_GAP:
                pending = sorted((lk for lk in LOCKS if lk.name in eff
                                  and now >= lk.next_try and needs_capture(mem, lk)),
                                 key=lambda lk: lk.next_try)[:4]
                if pending:
                    try:
                        run_window(pid, mem, pending)
                    except OSError as e:
                        log(f"window failed: {e}")
                    last_window = time.time()
            if not once:
                serve_fill(pid, mem)
                map_step(pid, mem)
                harpoon_step(pid, mem)
            apply_locks(mem, once)
            if once:
                return
            if BACKEND.find_pid() != pid:
                return
            interval = (0.05 if GOD["on"] or LIFT["on"] or JUMP["on"] or HARPOON["scan"] or "nitro" in AUTO else
                        0.1 if FURY["on"] else 0.2)
            end = time.time() + interval
            while True:                       # a jump lasts a fraction of a second: look often
                if JUMP["on"] and not once:
                    jump_step(mem)
                left = end - time.time()
                if left <= 0:
                    break
                time.sleep(min(0.005, left))
    finally:
        try:
            stop_modes(mem)
        finally:
            mem.close()

def main():
    global BACKEND
    BACKEND = linux_backend.LinuxBackend()
    once = "--once" in sys.argv
    if "--auto" in sys.argv:
        rest = sys.argv[sys.argv.index("--auto") + 1:]
        names = []
        for word in rest:                      # "--auto nitro car" or "--auto nitro,car"
            if word.startswith("--"):
                break
            names += word.replace(",", " ").split()
        AUTO.clear()
        AUTO.update((n, True) for n in names)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    os.makedirs(REQ_DIR, mode=0o700, exist_ok=True)
    try:
        while True:
            pid = BACKEND.find_pid()
            if pid is not None:
                guard(pid, once)
                if once:
                    return
            elif once:
                sys.exit("MadMax.exe is not running")
            else:
                serve_fill(None, None)   # answer status while the game is closed
            time.sleep(WAIT)
    except KeyboardInterrupt:
        pass                                  # SIGTERM from systemctl stop

if __name__ == "__main__":
    main()
