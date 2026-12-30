#!/usr/bin/env python3
"""Keep Mad Max (Proton) stats topped up: Magnum Opus health, canteen, nitro,
rifle ammo, fuel and Max health.

Waits for MadMax.exe and goes back to waiting when it exits.
- Car health: pointer chain from MadMax.exe+0x17FF3B0, resolved every tick.
- Everything else: the object is captured with a hardware breakpoint
  (mmptrace), checked by a fingerprint before every write, and captured again
  only when the check fails. All pending captures share one short window, with
  a growing wait after a miss, so the game is almost never traced. Once a lock has been captured, only the
  threads that ran its instruction are traced next time.
Needs CAP_SYS_PTRACE (see install-mm-guard.sh).
Usage: mm-guard.py [--once] [--auto nitro,water,...]
  --auto limits what is kept topped up on its own (default: everything, with
  "car" for the Magnum Opus health). Every resource can still be filled on
  demand with mm-fill.
"""
import os, signal, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mmptrace

BASE = 0x140000000
CAR_START = BASE + 0x17FF3B0
CAR_OFFS = [0x740, 0x0, 0x20, 0xBD8, 0x298, 0x128, 0x2A0]   # applied in this order
CAR_LOW = 30.0       # below this the car is put back at CAR_FILL
CAR_FILL = 90.0
CAR_GOD_FLOOR = 5.0   # godmode: the car never goes below this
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
                 maxsane=None, fresh=False):
        self.maxsane, self.fresh = maxsane, fresh   # maxsane: refuse to write above this; fresh: never trust an old capture
        self.scan, self.next_scan, self.scan_gap = scan, 0.0, SCAN_GAP   # scan: find objects by fingerprint, no tracing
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
        self.mine = None          # multi: the object that once held the highest charge
        self.objs = []
        self.next_try = 0.0
        self.delay = BACK_MIN

LOCKS = [
    # canteen: movss xmm0,[rcx+0C] with rdi == 0x48; 0..1000, drains to 10%, back at 90%
    Lock("water", "F3 0F 10 41 0C 48 8B", "rcx", 0xC, 900.0, {8: 8},
         trigger=100.0, cond=("rdi", 0x48), full=1000.0, hint="desça do carro e olhe o cantil"),
    # nitro: object with marker 0x8D5613DD at +0x38; float charge, max about 4; spends down to 1 charge, then back to 4
    Lock("nitro", "0F 29 74 24 20 48 8B 3B", "rcx", 0x0, 4.0, {0x38: 0x8D5613DD},
         trigger=1.5, multi=True, min_val=0.01, scan=True, hint="entre num veículo com nitro"),
    # rifle ammo: entry {id 0x33F90C70, u16 count} in the 8-byte ammo table (same
    # instruction as the Thunderpoon). Always kept at 10.
    Lock("rifle", "C3 0F B7 40 04 C3", "rax", 0x4, 10, {0: 0x33F90C70},
         fmt="<H", skip=1, hint="abra o inventário de armas"),
    # Max health: mov eax,[rcx+1C]; 0..1000. In godmode: below 5% (50) back at 90%. min_val 1 leaves
    # death alone; vtable 0x141289298 at +0 identifies the object.
    Lock("health", "8B 41 1C 89 47 FC", "rcx", 0x1C, 900.0, {0: 0x41289298, 4: 0x1},
         trigger=50.0, min_val=1.0, full=1000.0, scan=True, maxsane=2000.0,
         hint="tente de novo em alguns segundos"),
    # Thunderpoon: entry {id 0xDE7296A9, u16 count} in the 8-byte ammo table; rax at
    # movzx eax,[rax+4] (the AOB starts one byte before it). Always kept at 3.
    Lock("thunder", "C3 0F B7 40 04 C3", "rax", 0x4, 3, {0: 0xDE7296A9},
         fmt="<H", skip=1, hint="abra o inventário de armas"),
    # Fury: movss xmm1,[rax+rbx] when r12 == 0x5F; the float is at rbx+eax, 0..750 (the
    # table's "max" is 750). Captured fresh at every request (the record has no fingerprint).
    Lock("fury", "F3 0F 10 0C 18 48", "rbx+eax", 0x0, 750.0, {}, cond=("r12", 0x5F),
         full=750.0, maxsane=1500.0, fresh=True, hint="entre numa luta e tente de novo"),
    # car fuel: movss [rbx+0C],xmm0; a full tank is about 44. Gauge drops to ~80%
    # (below 35) and is put back at ~90% (40).
    Lock("fuel", "F3 0F 11 43 0C 76", "rbx", 0xC, 40.0, {0: 0x07CDE9F2, 8: 4}, trigger=35.0,
         full=44.0, hint="dirija um pouco"),
]

def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)

def ptr(mem, addr):
    mem.seek(addr)
    data = mem.read(8)
    if len(data) != 8:
        raise OSError("short read")
    return struct.unpack("<Q", data)[0]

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

def obj_ok(mem, lk, obj):
    try:
        for off, want in lk.fp.items():
            mem.seek(obj + off)
            if struct.unpack("<I", mem.read(4))[0] != want:
                return False
    except (OSError, struct.error):
        return False
    return True

def read_val(mem, lk, obj):
    mem.seek(obj + lk.off)
    return struct.unpack(lk.fmt, mem.read(struct.calcsize(lk.fmt)))[0]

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

def scan_objects(pid, mem, lk):
    """Find objects by their fingerprint with plain reads (no ptrace, nothing can freeze)."""
    off, want = next(iter(lk.fp.items()))
    needle = struct.pack("<I", want)
    found = []
    with open(f"/proc/{pid}/maps") as maps:
        regions = [l.split()[:2] for l in maps]
    for rng, perms in regions:
        if "rw" not in perms:
            continue
        lo, hi = (int(x, 16) for x in rng.split("-"))
        lo, hi = max(lo, SCAN_LO), min(hi, SCAN_HI)
        for start in range(lo, hi, 1 << 24):
            try:
                mem.seek(start)
                data = mem.read(min(1 << 24, hi - start))
            except (OSError, ValueError):
                break
            i = data.find(needle)
            while i != -1:
                obj = start + i - off
                if i % 4 == 0 and obj > 0 and obj_ok(mem, lk, obj):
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
        log(f"{lk.name}: encontrado por varredura {len(new)} objeto(s)")
    else:
        lk.scan_gap = min(lk.scan_gap * 2, SCAN_MAX)
    return bool(new)

def run_window(pid, mem, pending, secs=WINDOW_SECS):
    specs = []
    for lk in pending:
        if lk.target is None:
            found = mmptrace.scan(pid, lk.aob)
            lk.target = found[0] + lk.skip if found else 0
        if lk.target:
            def pred(r, lk=lk):
                if lk.cond and r[lk.cond[0]] != lk.cond[1]:
                    return False
                return obj_ok(mem, lk, obj_of(lk, r))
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
    results, hit_tids = mmptrace.capture_multi(pid, [sp for _, sp in specs], secs, only)
    now = time.time()
    for (lk, _), seen, tids in zip(specs, results, hit_tids):
        objs = []
        for key in seen:
            o = obj_of(lk, mmptrace.regs_dict(key))
            if o not in objs:
                objs.append(o)
        lk.tids = tids or None
        if objs:
            log(f"{lk.name}: capturado {[hex(o + lk.off) for o in objs]}")
            lk.guessed = False
            lk.objs = (lk.objs + [o for o in objs if o not in lk.objs]) if lk.multi else objs[:1]
            lk.delay = BACK_MIN
        else:
            lk.delay = min(lk.delay * 2, BACK_MAX)
        lk.next_try = now + lk.delay

def sane(lk, v):
    """A real charge: exactly 0, or between min_val and twice the fill. Rejects stale
    memory that still carries the marker (integers read as floats: 4e-45, or 7e31)."""
    return v == 0 or lk.min_val <= v <= lk.fill * 2

def update_mine(mem, lk):
    """Remember the player's object (the charged one) so it is still topped up at 0."""
    if lk.mine not in lk.objs:
        lk.mine = None
    if lk.mine is None:
        best, best_v = None, 0.0
        for o in lk.objs:
            try:
                v = read_val(mem, lk, o)
            except (OSError, struct.error):
                continue
            if v > 0 and sane(lk, v) and v > best_v:
                best, best_v = o, v
        lk.mine = best

def apply_locks(mem, once, auto):
    for lk in LOCKS:
        if lk.name not in auto:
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
                if (lk.min_val <= cur or o == lk.mine) and cur < lk.trigger:
                    mem.seek(o + lk.off)
                    mem.write(struct.pack(lk.fmt, lk.fill))
                    if not once and time.time() - lk.last_log > 5:
                        lk.last_log = time.time()
                        log(f"{lk.name}: {cur:.4g} -> {lk.fill}")
                if once:
                    print(f"{lk.name} at {o + lk.off:#x} value {cur}")
            except (OSError, struct.error):
                lk.objs.remove(o)

# Scrap: stat record {hash 0x61B297C4 at +0, type 0x44 at +8, float at +0xC}, found by a
# read-only scan (no tracing). Not in LOCKS: only mm-fill scrap[=N] touches it, and it adds.
SCRAP = Lock("scrap", "", "rdi", 0xC, 0.0, {0: 0x61B297C4, 8: 0x44}, scan=True)
SCRAP_ADD, SCRAP_MAX = 5000.0, 999999.0

# Godmode: "mov [r11+0E9],al" is preceded by "movzx eax,byte [rip+disp]"; that global byte
# is copied into the character's invulnerable flag. on = 1, off = 0. It runs for every
# character, so enemies may become invulnerable too.
GOD_AOB = "41 88 83 E9 00 00 00"
god_instr = None
GOD = {"on": False, "last_log": 0.0, "synced": False}   # set by mm-fill god=on: re-armed when the game clears it, and the car is kept at 100

def set_god(on):
    """Godmode on also means the 3x jump (the jump only exists while godmode is on)."""
    GOD["on"] = JUMP["on"] = bool(on)
    JUMP["mult"], JUMP["cur"], JUMP["next_try"] = JUMP_DEFAULT, None, 0.0


def god_flag_addr(pid, mem):
    """Address of the global godmode byte, decoded from the movzx that precedes the AOB."""
    global god_instr
    if god_instr is None:
        found = mmptrace.scan(pid, GOD_AOB)
        if not found:
            raise OSError("godmode instruction not found")
        god_instr = found[0]
    mem.seek(god_instr - 7)
    code = mem.read(7)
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

# Higher jump, only while godmode is on (set_god). The game does the whole jump (animation, gravity, landing); while it rises we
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
        mem.seek(addr - POS_OFF + JUMP_VEL_OFF)
        v = struct.unpack("<f", mem.read(4))[0]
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
            mem.seek(addr + 4)
            mem.write(struct.pack("<f", z + step))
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
            log(f"up: a altura real ({z:.1f}) fugiu do esperado ({last:.1f}); soltei")
            return
        if now >= LIFT["until"]:
            mem.seek(LIFT["addr"] + 4)
            mem.write(struct.pack("<f", LIFT["target"]))     # land exactly on the target, then let go
            LIFT["on"] = False
            return
        frac = min(1.0, max(0.0, (now - LIFT["start"]) / LIFT_RISE))
        goal = LIFT["z0"] + (LIFT["target"] - LIFT["z0"]) * frac
        mem.seek(LIFT["addr"] + 4)
        mem.write(struct.pack("<f", goal))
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
    mem.seek(addr)
    x, z, y = struct.unpack("<3f", mem.read(12))
    if not all(abs(v) < 1e6 for v in (x, z, y)):   # also rejects nan
        raise OSError("not a position")
    return x, z, y

REQ_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "mm-guard")
REQ = os.path.join(REQ_DIR, "fill")
RES = os.path.join(REQ_DIR, "result")
CAR_FULL = 100.0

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
    extra = ["scrap", "god", "fury", "up", "pos"]   # not part of "all"; scrap=20000 god=on fury=on up=10
    every = [lk.name for lk in LOCKS if lk.name not in extra] + ["car"]
    opts, plain = {}, []
    for tok in names:
        name, _, value = tok.partition("=")
        plain.append(name)
        if value:
            opts[name] = value
    want = list(every) if not plain or "all" in plain else list(plain)
    if "all" in plain:
        want += [n for n in plain if n in extra]
    if "god" in want and opts.get("god", "").lower() == "on":
        want += [n for n in every if n not in want]       # god=on tops everything up first, like "all"
    notes = []
    mode = opts.get("fury", "").lower()
    if "fury" in want and mode in ("on", "off"):
        FURY["on"], FURY["next"] = mode == "on", 0.0
        if mode == "off":
            want.remove("fury")               # nothing to fill, just stop holding it
            notes.append("fury: modo contínuo desligado")
        else:
            notes.append("fury: modo contínuo ligado (sempre cheia até fury=off)")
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
        changes = []
        for o in list(lk.objs):
            try:
                before = read_val(mem, lk, o)
                if lk.multi and (not sane(lk, before) or (o != lk.mine and before == 0)):
                    continue                  # garbage, or idle object of another vehicle
                if lk.maxsane is not None and not 0 <= before <= lk.maxsane:
                    continue                  # not what we think it is
                if lk.scan and not obj_ok(mem, lk, o):
                    continue
                mem.seek(o + lk.off)
                mem.write(struct.pack(lk.fmt, lk.full))
                changes.append(before)
            except (OSError, struct.error):
                lk.objs.remove(o)
        if not changes:
            lines.append(f"{lk.name}: não achei ({lk.hint}) e tente de novo")
        for before in changes:
            lines.append(f"{lk.name}: já estava cheio ({before:g})" if before >= lk.full
                         else f"{lk.name}: {before:.4g} -> {lk.full:g}")
    if "car" in want:
        try:
            addr = car_addr(mem)
            mem.seek(addr)
            before = struct.unpack("<f", mem.read(4))[0]
            mem.seek(addr)
            mem.write(struct.pack("<f", CAR_FULL))
            lines.append(f"car: já estava cheio ({before:g})" if before >= CAR_FULL
                         else f"car: {before:.4g} -> {CAR_FULL:g}")
        except OSError:
            lines.append("car: não achei (entre no carro) e tente de novo")
    if "scrap" in want:
        try:
            raw = opts.get("scrap")
            amount = SCRAP_ADD if raw is None else float(raw.replace(",", "."))
            if not 0 < amount <= SCRAP_MAX:
                raise ValueError
        except ValueError:
            lines.append(f"scrap: informe uma quantia de 1 a {SCRAP_MAX:g}, ex.: mm-fill scrap=20000")
        else:
            SCRAP.objs = [o for o in SCRAP.objs if obj_ok(mem, SCRAP, o)]
            if not SCRAP.objs:
                SCRAP.objs = scan_objects(pid, mem, SCRAP)
            if not SCRAP.objs:
                lines.append("scrap: não achei (volte ao jogo, fora do menu) e tente de novo")
            else:
                o = SCRAP.objs[0]
                try:
                    before = read_val(mem, SCRAP, o)
                    if not 0 <= before <= SCRAP_MAX:
                        raise OSError("valor inválido")
                    new = min(before + amount, SCRAP_MAX)
                    mem.seek(o + SCRAP.off)
                    mem.write(struct.pack("<f", new))
                    lines.append(f"scrap: {before:g} -> {new:g}" + (" (limite)" if new == SCRAP_MAX else ""))
                except (OSError, struct.error):
                    SCRAP.objs = []
                    lines.append("scrap: registro inválido agora, tente de novo")
    if "god" in want:
        state = opts.get("god", "").lower()
        wanted = {"on": 1, "1": 1, "off": 0, "0": 0}.get(state)
        try:
            flag = god_flag_addr(pid, mem)
            mem.seek(flag)
            before = mem.read(1)[0]
            if before not in (0, 1):
                raise OSError("unexpected flag value")
            if wanted is None:
                set_god(before)
                lines.append(f"god: {'ligado' if before else 'desligado'} (use god=on ou god=off)")
            else:
                mem.seek(flag)
                mem.write(bytes([wanted]))
                set_god(wanted)
                lines.append(f"god: {'ligado (Max invulnerável e resgatado abaixo de 5%, carro com piso de 5%, pulo ' + format(JUMP['mult'], 'g') + 'x)' if wanted else 'desligado'}"
                             + (" (já estava)" if before == wanted else ""))
        except OSError:
            lines.append("god: não achei a instrução do godmode (o jogo está aberto?)")
    if "up" in want or "pos" in want:
        try:
            amount = 0.0
            if "up" in want:
                raw = opts.get("up")
                amount = UP_DEFAULT if raw is None else float(raw.replace(",", "."))
                if not 0 < amount <= UP_MAX:
                    raise ValueError
        except ValueError:
            lines.append(f"up: informe a altura de 1 a {UP_MAX:g} metros, ex.: mm-fill up=6")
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
                    lines.append(f"up: altura {z:.1f} -> {z + amount:.1f} em {LIFT_RISE:g} s (X {x:.0f}, Y {y:.0f})")
                else:
                    lines.append(f"pos: X {x:.1f}  Y {y:.1f}  altura {z:.1f}")
            except OSError:
                lines.append("up: não achei o Max (volte ao jogo, fora do menu) e tente de novo")
    unknown = [n for n in want if n not in every + extra]
    lines += [f"{n}: nome desconhecido (use: {' '.join(every + extra)} all)" for n in unknown]
    log("mm-fill: " + "; ".join(lines))
    with open(RES, "w") as f:
        f.write("\n".join(lines) + "\n")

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
                mem.seek(o + lk.off)
                mem.write(struct.pack(lk.fmt, lk.full))
        except (OSError, struct.error):
            lk.objs.remove(o)

def god_sync(pid, mem):
    """After a restart: adopt the godmode state the game already has (also drives the jump)."""
    flag = god_flag_addr(pid, mem)
    mem.seek(flag)
    value = mem.read(1)[0]
    if value in (0, 1):
        set_god(value)

def god_keep(pid, mem):
    """The game clears the godmode byte now and then (a cutscene, a mission, a load).
    While godmode is on, put it back at once. Returns true when it had to."""
    flag = god_flag_addr(pid, mem)
    mem.seek(flag)
    if mem.read(1)[0] != 0:
        return False
    mem.seek(flag)
    mem.write(b"\x01")
    if time.time() - GOD["last_log"] > 5:
        GOD["last_log"] = time.time()
        log("god: o jogo desligou o godmode, religado")
    return True

def active_auto(auto):
    """Godmode also keeps the Max's health from dying (the 5% rescue of the health lock)."""
    return set(auto) | {"health"} if GOD["on"] else set(auto)

def car_step(mem, auto):
    """Godmode: the car takes damage as usual but is never allowed below CAR_GOD_FLOOR (it
    stays there and Chum repairs it). Otherwise the 30% floor puts it back at CAR_FILL.
    A destroyed car (0) is never revived."""
    addr = car_addr(mem)
    mem.seek(addr)
    cur = struct.unpack("<f", mem.read(4))[0]
    if GOD["on"]:
        if 0.0 < cur < CAR_GOD_FLOOR:
            mem.seek(addr)
            mem.write(struct.pack("<f", CAR_GOD_FLOOR))
    elif "car" in auto and 0.0 < cur < CAR_LOW:
        mem.seek(addr)
        mem.write(struct.pack("<f", CAR_FILL))
    return addr, cur

def guard(pid, once, auto):
    GOD["on"], GOD["synced"], FURY["on"], LIFT["on"] = False, False, False, False
    JUMP.update(on=False, rcx=None, addr=None, next_try=0.0, delay=5.0, cur=None, prev=None)
    for lk in LOCKS:
        lk.target, lk.tids, lk.objs, lk.next_try, lk.delay = None, None, [], 0.0, BACK_MIN
        lk.next_scan, lk.scan_gap = 0.0, SCAN_GAP
    last_window = 0.0
    os.makedirs(REQ_DIR, mode=0o700, exist_ok=True)
    with open(f"/proc/{pid}/mem", "r+b", 0) as mem:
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
                    log(f"fury: janela falhou: {e}")
            if GOD["on"] and not once:
                try:
                    god_keep(pid, mem)
                except OSError:
                    pass                  # game loading; try again next cycle
            try:
                addr, cur = car_step(mem, auto)
                if once:
                    print(f"car health {cur} at {addr:#x}")
            except OSError:
                pass                      # chain not valid right now (loading, menu)
            eff = active_auto(auto)
            now = time.time()
            for lk in LOCKS:
                if lk.scan and lk.name in eff and now >= lk.next_scan and needs_capture(mem, lk):
                    try:
                        rescan(pid, mem, lk)
                    except OSError as e:
                        log(f"varredura falhou: {e}")
            now = time.time()
            if now - last_window >= WINDOW_GAP:
                pending = sorted((lk for lk in LOCKS if lk.name in eff
                                  and now >= lk.next_try and needs_capture(mem, lk)),
                                 key=lambda lk: lk.next_try)[:4]
                if pending:
                    try:
                        run_window(pid, mem, pending)
                    except OSError as e:
                        log(f"janela falhou: {e}")
                    last_window = time.time()
            if not once:
                serve_fill(pid, mem)
            apply_locks(mem, once, eff)
            if once:
                return
            if mmptrace.game_pid() != pid:
                return
            interval = 0.05 if GOD["on"] or LIFT["on"] or JUMP["on"] else 0.1 if FURY["on"] else 0.2
            end = time.time() + interval
            while True:                       # a jump lasts a fraction of a second: look often
                if JUMP["on"] and not once:
                    jump_step(mem)
                left = end - time.time()
                if left <= 0:
                    break
                time.sleep(min(0.005, left))

def main():
    once = "--once" in sys.argv
    auto = {lk.name for lk in LOCKS} | {"car"}
    if "--auto" in sys.argv:
        rest = sys.argv[sys.argv.index("--auto") + 1:]
        names = []
        for word in rest:                      # "--auto nitro car" or "--auto nitro,car"
            if word.startswith("--"):
                break
            names += word.replace(",", " ").split()
        auto = set(names)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        while True:
            pid = mmptrace.game_pid()
            if pid is not None:
                guard(pid, once, auto)
                if once:
                    return
            elif once:
                sys.exit("MadMax.exe is not running")
            time.sleep(WAIT)
    except KeyboardInterrupt:
        pass                                  # SIGTERM from systemctl stop

if __name__ == "__main__":
    main()
