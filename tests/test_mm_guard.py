"""Checks for the nitro safety rules of mm-guard.py. Run: python3 test_mm_guard.py"""
import importlib.util
import json
import os
import struct
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mg", os.path.join(HERE, "..", "src", "mm-guard.py"))
mg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mg)

MARKER = 0x8D5613DD


class FakeMem:
    """Just enough of a file object over a bytearray."""
    def __init__(self, size=0x1000):
        self.buf, self.pos = bytearray(size), 0
    def seek(self, pos):
        self.pos = pos
    def read(self, n):
        data = bytes(self.buf[self.pos:self.pos + n])
        if len(data) < n:
            raise OSError("out of range")
        return data
    def write(self, data):
        self.buf[self.pos:self.pos + len(data)] = data
    def put(self, obj, charge, marker=MARKER):
        struct.pack_into("<f", self.buf, obj, charge)
        struct.pack_into("<I", self.buf, obj + 0x38, marker)
    def get(self, obj):
        return struct.unpack_from("<f", self.buf, obj)[0]
    def raw(self, obj):
        return struct.unpack_from("<I", self.buf, obj)[0]


def nitro():
    lk = next(x for x in mg.LOCKS if x.name == "nitro")
    lk.objs, lk.mine, lk.peak = [], None, 4.0     # capacity known: four charges
    clean_nitro(lk)
    mg.AUTO = {"nitro": True}
    return lk


def clean_nitro(lk):
    lk.last, lk.drops, lk.opeak, lk.peak_owner = {}, {}, {}, None


def player_boosts(lk, mem, obj, full=4.0):
    """Show the service the player using the boost once: its charge falls by one."""
    mem.put(obj, full)
    mg.update_mine(mem, lk)
    mem.put(obj, full - 1.0)
    mg.update_mine(mem, lk)
    assert mg.mine_confirmed(lk) and lk.mine == obj


def test_sane():
    lk = nitro()
    assert mg.sane(lk, 0.0) and mg.sane(lk, 1.0) and mg.sane(lk, 4.0)
    assert not mg.sane(lk, 4.2e-45)      # integer 3 read as a float
    assert not mg.sane(lk, 3.3e-41)
    assert not mg.sane(lk, 7.2e31)
    assert not mg.sane(lk, 0.005)


def test_only_real_objects_are_written():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.objs = [0x100]
    player_boosts(lk, mem, 0x100)        # the player's object is known
    mem.put(0x100, 0.5)                  # player below the capacity
    mem.put(0x200, 0.0)                  # stale memory with the marker...
    struct.pack_into("<I", mem.buf, 0x200, 3)   # ...holding the integer 3
    mem.put(0x300, 0.0)                  # idle vehicle of someone else
    mem.put(0x400, 1.0, marker=0)        # marker gone: object was freed
    lk.objs = [0x100, 0x200, 0x300, 0x400]
    mg.apply_locks(mem, True)
    assert mem.get(0x100) == 4.0
    assert mem.raw(0x200) == 3
    assert mem.get(0x300) == 0.0
    assert mem.get(0x400) == 1.0
    assert 0x200 not in lk.objs and 0x400 not in lk.objs


def test_automatic_boost_keeps_the_charges_always_full():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.objs = [0x100]
    player_boosts(lk, mem, 0x100)        # learns the player's object
    for charges in (3.0, 2.0, 1.5, 0.6, 0.0):
        mem.put(0x100, charges)
        mg.apply_locks(mem, True)
        assert mem.get(0x100) == 4.0, charges


def test_mine_is_refilled_at_zero_but_never_garbage():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.objs = [0x100]
    player_boosts(lk, mem, 0x100, full=4.0)   # learns the player's object
    assert lk.mine == 0x100
    mem.put(0x100, 0.0)
    mg.apply_locks(mem, True)
    assert mem.get(0x100) == 4.0


def test_garbage_is_never_chosen_as_mine():
    lk, mem = nitro(), FakeMemory(FakeMem())
    mem.put(0x100, 4.2e-45)
    mem.put(0x200, 7.2e31)
    lk.objs = [0x100, 0x200]
    mg.update_mine(mem, lk)
    assert lk.mine is None


class SparseMem:
    """Memory with holes: only the written ranges exist."""
    def __init__(self):
        self.cells, self.pos = {}, 0
    def put(self, addr, data):
        for i, b in enumerate(data):
            self.cells[addr + i] = b
    def seek(self, pos):
        self.pos = pos
    def read(self, n):
        try:
            return bytes(self.cells[self.pos + i] for i in range(n))
        except KeyError:
            raise OSError("unmapped")
    def write(self, data):
        self.put(self.pos, data)


class FakeMemory:
    """Memory over a FakeMem or SparseMem file object."""
    def __init__(self, f):
        self._f = f
    def read(self, addr, n):
        self._f.seek(addr)
        data = self._f.read(n)
        if len(data) != n:
            raise OSError("short read")
        return data
    def write(self, addr, data):
        self._f.seek(addr)
        self._f.write(data)
    def __getattr__(self, name):
        return getattr(self._f, name)


class FakeBackend:
    """MemoryBackend over simple lists the test sets."""
    def __init__(self, f, pid=1):
        self._f, self._pid = f, pid
        self.regions_list = []
        self.scan_map = {}
        self.capture = ([], [set()])
    def find_pid(self):
        return self._pid
    def attach(self, pid):
        return FakeMemory(self._f)
    def regions(self, pid):
        return self.regions_list
    def scan(self, pid, pattern):
        return self.scan_map.get(pattern, [])
    def capture_breakpoints(self, pid, specs, secs=0, only_tids=None):
        return self.capture
    build = "1:00000001"
    def game_build(self, pid):
        return self.build


mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))


def run_fill(tmp, mem, text):
    mg.REQ, mg.RES = os.path.join(tmp, "fill"), os.path.join(tmp, "result")
    open(mg.REQ, "w").write(text)
    mg.serve_fill(1, mem)
    return open(mg.RES).read()


def test_scrap_adds_and_is_capped():
    import tempfile
    mem, rec = FakeMemory(SparseMem()), 0x30000
    mem.put(rec, struct.pack("<II", 0x61B297C4, 0) + struct.pack("<I", 0x44) + struct.pack("<f", 51.0))
    mg.SCRAP.objs = [rec]
    def scrap():
        return struct.unpack("<f", mem.read(rec + 0xC, 4))[0]
    with tempfile.TemporaryDirectory() as tmp:
        assert "51 -> 5051" in run_fill(tmp, mem, "scrap")
        assert scrap() == 5051.0
        assert "5051 -> 25051" in run_fill(tmp, mem, "scrap=20000")
        assert "give an amount" in run_fill(tmp, mem, "scrap=0")
        assert "give an amount" in run_fill(tmp, mem, "scrap=-5")
        assert "give an amount" in run_fill(tmp, mem, "scrap=abc")
        assert scrap() == 25051.0
        assert "(limit)" in run_fill(tmp, mem, "scrap=999999")
        assert scrap() == mg.SCRAP_MAX
        mem.put(rec, struct.pack("<I", 0))             # record gone: fingerprint fails
        mg.SCRAP.objs = [rec]
        assert "not found" in run_fill(tmp, mem, "scrap")


def test_scrap_is_not_part_of_all():
    import tempfile
    mem = FakeMemory(SparseMem())
    with tempfile.TemporaryDirectory() as tmp:
        mg.SCRAP.objs = []
        out = run_fill(tmp, mem, "all")
        assert "scrap" not in out


def test_godmode_toggles_the_global_byte():
    import tempfile
    mem, instr, flag = FakeMemory(SparseMem()), 0x50000, 0x60000
    mem.put(instr - 7, b"\x0f\xb6\x05" + struct.pack("<i", flag - instr))
    mem.put(flag, b"\x00")
    mg.god_instr = None
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.scan_map = {mg.GOD_AOB: [instr]}
    def state():
        return mem.read(flag, 1)[0]
    with tempfile.TemporaryDirectory() as tmp:
        assert "off (use god" in run_fill(tmp, mem, "god")
        assert "on" in run_fill(tmp, mem, "god=on") and state() == 1
        assert "(already)" in run_fill(tmp, mem, "god=on")
        assert "off" in run_fill(tmp, mem, "god=off") and state() == 0
        mem.put(flag, b"\x07")                          # not a flag: refuse to touch it
        assert "not found" in run_fill(tmp, mem, "god=on") and state() == 7
        mem.put(flag, b"\x00")
        mem.put(instr - 7, b"\x90" * 7)                 # wrong code before: refuse
        assert "not found" in run_fill(tmp, mem, "god=on") and state() == 0


def test_godmode_keeps_the_car_at_100():
    mem, car = FakeMemory(SparseMem()), 0x70000
    mg.car_addr = lambda m: car
    def put(v):
        mem.put(car, struct.pack("<f", v))
    def get():
        return struct.unpack("<f", mem.read(car, 4))[0]
    mg.AUTO = {}
    mg.CAR_REPAIR.update(active=False, last=None)
    mg.GOD["on"] = True
    put(60.0); mg.car_step(mem)
    assert get() == 100.0                             # godmode: the car is indestructible, always at 100
    put(3.0); mg.car_step(mem)
    assert get() == 100.0
    put(100.0); mg.car_step(mem)
    assert get() == 100.0
    put(0.0); mg.car_step(mem)
    assert get() == 0.0                               # already destroyed: never revived
    mg.GOD["on"] = False


def test_automatic_car_repair_is_slow_starts_below_90_and_goes_up_to_100():
    mem, car = FakeMemory(SparseMem()), 0x70000
    real = mg.car_addr
    mg.car_addr = lambda m: car
    def put(v):
        mem.put(car, struct.pack("<f", v))
    def get():
        return struct.unpack("<f", mem.read(car, 4))[0]
    mg.GOD["on"] = False
    mg.AUTO = {"car": True}
    mg.CAR_REPAIR.update(active=False, last=None)
    try:
        put(95.0); mg.car_step(mem, now=0.0)
        assert get() == 95.0                          # above 90: untouched
        put(80.0); mg.car_step(mem, now=1.0)
        assert get() == 80.0                          # starts here: no jump
        mg.car_step(mem, now=2.0)
        assert abs(get() - (80.0 + mg.CAR_REPAIR_RATE)) < 1e-3     # a little per second
        now, last = 2.0, get()
        while get() < 100.0 and now < 100:            # keeps going past 90 until it is full
            now += 1.0
            mg.car_step(mem, now=now)
            assert get() >= last
            last = get()
        assert get() == 100.0 and not mg.CAR_REPAIR["active"]
        put(95.0); mg.car_step(mem, now=now + 1.0)
        assert get() == 95.0                          # a new repair only starts below 90
        put(70.0); mg.car_step(mem, now=now + 2.0)
        mg.car_step(mem, now=now + 60.0)              # a long gap (menu) never jumps more than a second
        assert get() <= 70.0 + mg.CAR_REPAIR_RATE + 1e-3
        put(0.0); mg.car_step(mem, now=now + 61.0)
        assert get() == 0.0                           # destroyed: never revived
    finally:
        mg.car_addr = real
        mg.CAR_REPAIR.update(active=False, last=None)


def test_godmode_turns_the_car_and_health_modes_off():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.AUTO = {"car": True, "heal": True, "nitro": True}
    try:
        mg.set_god(True)
        assert mg.AUTO == {"nitro": True}                   # enabling godmode drops both
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "auto=car,heal,nitro")
        assert mg.AUTO == {"nitro": True} and "car" in out, (out, mg.AUTO)   # and they cannot be turned on again
    finally:
        mg.GOD["on"] = False
        mg.AUTO = {}


def _heal_world(value):
    mem = FakeMemory(SparseMem())
    lk = next(l for l in mg.LOCKS if l.name == "health")
    obj = 0x20000
    mem.put(obj, struct.pack("<II", 0x41289298, 1))
    mem.put(obj + 0x1C, struct.pack("<f", value))
    lk.objs = [obj]
    mg.HEAL.update(active=False, last=None)
    return mem, lk, obj


def _heal_val(mem, obj):
    return struct.unpack("<f", mem.read(obj + 0x1C, 4))[0]


def test_automatic_health_is_slow_starts_below_90_and_goes_up_to_100():
    mem, lk, obj = _heal_world(950.0)
    mg.GOD["on"] = False
    mg.AUTO = {"heal": True}
    try:
        mg.heal_step(mem, now=0.0)
        assert _heal_val(mem, obj) == 950.0                 # above 90%: untouched
        mem.put(obj + 0x1C, struct.pack("<f", 800.0))
        mg.heal_step(mem, now=1.0)
        assert _heal_val(mem, obj) == 800.0                 # starts here: no jump
        mg.heal_step(mem, now=2.0)
        assert abs(_heal_val(mem, obj) - (800.0 + mg.HEAL_RATE)) < 1e-3   # 2% of 1000 a second
        now = 2.0
        while _heal_val(mem, obj) < 1000.0 and now < 100:   # keeps going past 90% until full
            now += 1.0
            mg.heal_step(mem, now=now)
        assert _heal_val(mem, obj) == 1000.0 and not mg.HEAL["active"]
        mem.put(obj + 0x1C, struct.pack("<f", 700.0)); mg.heal_step(mem, now=now + 1.0)
        mg.heal_step(mem, now=now + 60.0)                   # a long gap never jumps more than a second
        assert _heal_val(mem, obj) <= 700.0 + mg.HEAL_RATE + 1e-3
        mem.put(obj + 0x1C, struct.pack("<f", 0.0)); mg.heal_step(mem, now=now + 61.0)
        assert _heal_val(mem, obj) == 0.0                   # dead stays dead
        mem.put(obj + 0x1C, struct.pack("<f", 500.0)); mem.put(obj, struct.pack("<II", 0, 1))
        mg.heal_step(mem, now=now + 62.0); mg.heal_step(mem, now=now + 63.0)
        assert _heal_val(mem, obj) == 500.0                 # not the health object any more: untouched
    finally:
        lk.objs = []
        mg.HEAL.update(active=False, last=None)


def test_automatic_health_is_off_with_godmode_and_godmode_turns_it_off():
    mem, lk, obj = _heal_world(500.0)
    mg.AUTO = {"heal": True, "car": True}
    try:
        mg.set_god(True)
        assert mg.AUTO == {}                                # enabling godmode drops the health mode (and the car one)
        mg.AUTO["heal"] = True
        mg.heal_step(mem, now=0.0); mg.heal_step(mem, now=1.0)
        assert _heal_val(mem, obj) == 500.0                 # and while godmode is on it does nothing
        mg.set_god(False)
        mg.AUTO = {"heal": True}
        assert "health" in mg.scan_auto() and "health" not in mg.active_auto()   # scanned, never refilled by the lock
    finally:
        mg.GOD["on"] = False
        lk.objs = []
        mg.AUTO = {}
        mg.HEAL.update(active=False, last=None)


def test_auto_request_refuses_the_health_mode_while_godmode_is_on():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.AUTO = {}
    mg.GOD["on"] = True
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "auto=heal,car")
        assert "heal" in out and mg.AUTO == {}, (out, mg.AUTO)
    finally:
        mg.GOD["on"] = False
        mg.AUTO = {}


def test_godmode_rescues_the_max_below_5_percent_only():
    mem = FakeMemory(SparseMem())
    lk = next(l for l in mg.LOCKS if l.name == "health")
    mg.AUTO = {"nitro": True}
    assert lk.trigger == 50.0 and lk.scan and mg.active_auto() == {"nitro"}
    mg.GOD["on"] = True
    assert "health" in mg.active_auto()      # godmode adds the rescue by itself
    mg.GOD["on"] = False
    obj = 0x20000
    def setup(v, vtable=0x41289298):
        mg.AUTO = {"health": True}
        mem.put(obj, struct.pack("<II", vtable, 1))
        mem.put(obj + 0x1C, struct.pack("<f", v))
        lk.objs = [obj]
    def val():
        return struct.unpack("<f", mem.read(obj + 0x1C, 4))[0]
    setup(30.0); mg.apply_locks(mem, True)
    assert val() == 900.0                             # below 5% (50 of 1000): back to 90%
    setup(80.0); mg.apply_locks(mem, True)
    assert val() == 80.0                              # above 5%: damage is left alone
    setup(0.0); mg.apply_locks(mem, True)
    assert val() == 0.0                               # dead stays dead
    setup(30.0, vtable=0); mg.apply_locks(mem, True)
    assert val() == 30.0 and lk.objs == []            # the object is gone (fingerprint fails): untouched
    setup(1e9); mg.apply_locks(mem, True)
    assert val() == 1e9 and lk.objs == []             # garbage: untouched and dropped
    lk.objs = []


def test_godmode_is_re_armed_when_the_game_clears_it():
    mem, instr, flag = FakeMemory(SparseMem()), 0x50000, 0x60000
    mem.put(instr - 7, b"\x0f\xb6\x05" + struct.pack("<i", flag - instr))
    mg.god_instr = None
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.scan_map = {mg.GOD_AOB: [instr]}
    def state():
        return mem.read(flag, 1)[0]
    mem.put(flag, b"\x01")
    assert mg.god_keep(1, mem) is False and state() == 1     # still on: nothing to do
    mem.put(flag, b"\x00")                                  # the game clears it
    assert mg.god_keep(1, mem) is True and state() == 1      # put back
    mem.put(instr - 7, b"\x90" * 7)
    mg.god_instr = None
    try:
        mg.god_keep(1, mem)
        assert False, "must refuse unexpected code"
    except OSError:
        pass


def test_fury_address_is_rbx_plus_eax_and_always_fresh():
    lk = next(l for l in mg.LOCKS if l.name == "fury")
    regs = {"rbx": 0x1000, "rax": 0xFFFFFFFF00000040}      # only the low 32 bits count
    assert mg.obj_of(lk, regs) == 0x1040
    assert mg.obj_of(next(l for l in mg.LOCKS if l.name == "nitro"), {"rcx": 0x99}) == 0x99
    lk.objs = [0x1040]
    assert mg.needs_capture(FakeMemory(SparseMem()), lk) is True and lk.objs == []   # never reuse an old capture


def test_fury_fills_to_750_and_refuses_garbage():
    import tempfile
    mem, rec = FakeMemory(SparseMem()), 0x80000
    lk = next(l for l in mg.LOCKS if l.name == "fury")
    mg.run_window = lambda pid, m, pend, secs=0: [setattr(l, "objs", [rec]) for l in pend]
    def put(v):
        mem.put(rec, struct.pack("<f", v))
    def get():
        return struct.unpack("<f", mem.read(rec, 4))[0]
    with tempfile.TemporaryDirectory() as tmp:
        put(239.0)
        assert "239 -> 750" in run_fill(tmp, mem, "fury") and get() == 750.0
        assert "already full" in run_fill(tmp, mem, "fury")
        put(1e9)                                           # not a fury value: leave it alone
        assert "not found" in run_fill(tmp, mem, "fury") and get() == 1e9
        assert "fury" not in run_fill(tmp, mem, "all")    # not part of "all"
        assert "fury" in run_fill(tmp, mem, "all fury")   # but can be asked for next to it


def test_continuous_fury_holds_the_bar_and_stops_when_off():
    import tempfile
    mem, rec = FakeMemory(SparseMem()), 0x90000
    lk = next(l for l in mg.LOCKS if l.name == "fury")
    windows = []
    def fake_window(pid, m, pend, secs=0):
        windows.append(secs)
        for l in pend:
            l.objs = [rec]
    mg.run_window = fake_window
    def put(v):
        mem.put(rec, struct.pack("<f", v))
    def get():
        return struct.unpack("<f", mem.read(rec, 4))[0]
    mg.FURY["on"], mg.FURY["next"] = False, 0.0
    put(100.0); mg.fury_step(1, mem)
    assert get() == 100.0 and windows == []                  # off: nothing happens
    mg.FURY["on"] = True
    mg.fury_step(1, mem)
    assert get() == 750.0 and len(windows) == 1              # window, then full
    put(300.0); mg.fury_step(1, mem)
    assert get() == 750.0 and len(windows) == 1              # drained again: refilled, no new window yet
    mg.FURY["next"] = 0.0
    mg.fury_step(1, mem)
    assert len(windows) == 2                                 # re-confirms the address on schedule
    put(1e9); mg.fury_step(1, mem)
    assert get() == 1e9 and lk.objs == []                    # not a fury value: dropped, untouched
    mg.FURY["on"], mg.FURY["next"] = False, 0.0
    with tempfile.TemporaryDirectory() as tmp:
        assert "continuous mode on" in run_fill(tmp, mem, "fury=on") and mg.FURY["on"]
        assert "continuous mode off" in run_fill(tmp, mem, "fury=off") and not mg.FURY["on"]
        before = len(windows)
        run_fill(tmp, mem, "fury=off")
        assert len(windows) == before                        # off never captures or writes


def build_player(mem, rcx=0x100000, height=357.5):
    """A chain of five pointers ending at the struct with X, Z, Y."""
    nodes = [0x200000, 0x300000, 0x400000, 0x500000, 0x600000]
    cur = rcx
    for off, node in zip(mg.POS_CHAIN, nodes):
        mem.put(cur + off, struct.pack("<Q", node))
        cur = node
    addr = nodes[-1] + mg.POS_OFF
    mem.put(addr, struct.pack("<3f", -186.0, height, -79.0))
    return rcx, addr


def test_up_rises_smoothly_then_lets_go():
    import tempfile
    mem = FakeMemory(SparseMem())
    rcx, addr = build_player(mem)
    mg.run_window = lambda pid, m, pend, secs=0: [setattr(l, "objs", [rcx]) for l in pend]
    def z():
        return struct.unpack("<3f", mem.read(addr, 12))[1]
    mg.LIFT["on"] = False
    with tempfile.TemporaryDirectory() as tmp:
        assert "pos: X -186.0" in run_fill(tmp, mem, "pos") and z() == 357.5     # read only
        assert "357.5 -> 367.5" in run_fill(tmp, mem, "up=10") and z() == 357.5  # nothing written yet
        t0 = mg.LIFT["start"]
        mg.lift_step(mem, t0 + 0.2)
        assert abs(z() - 362.5) < 0.01                                           # halfway up
        mg.lift_step(mem, t0 + 0.45)
        assert z() == 367.5 and mg.LIFT["on"] is False                           # lands on the target, lets go
        mem.put(addr + 4, struct.pack("<f", 360.0)); mg.lift_step(mem, t0 + 0.6)
        assert z() == 360.0                                                      # never holds the height
        for bad in ("up=0", "up=-3", "up=101", "up=abc"):
            assert "give a height" in run_fill(tmp, mem, bad)
        assert "unknown name" in run_fill(tmp, mem, "hover=3")              # hover is gone
        assert "up" not in run_fill(tmp, mem, "all")


def test_lift_gives_up_when_the_real_height_drifts():
    import tempfile
    mem = FakeMemory(SparseMem())
    rcx, addr = build_player(mem)
    mg.run_window = lambda pid, m, pend, secs=0: [setattr(l, "objs", [rcx]) for l in pend]
    with tempfile.TemporaryDirectory() as tmp:
        run_fill(tmp, mem, "up=10")
        t0 = mg.LIFT["start"]
        mg.lift_step(mem, t0 + 0.2)                                              # mid-rise
        mem.put(addr + 4, struct.pack("<f", 100.0))                              # died / moved far away
        mg.lift_step(mem, t0 + 0.3)
        assert mg.LIFT["on"] is False
        assert struct.unpack("<f", mem.read(addr + 4, 4))[0] == 100.0                      # nothing written after


def jump_setup(mult=3.0):
    mem = FakeMemory(SparseMem())
    rcx, addr = build_player(mem)
    body = addr - mg.POS_OFF
    mg.JUMP.update(on=True, mult=mult, rcx=rcx, addr=addr, check=0.0, cur=None, last=-9.0, prev=None)
    def vel(v):
        mem.put(body + mg.JUMP_VEL_OFF, struct.pack("<f", v))
    def z():
        return struct.unpack("<3f", mem.read(addr, 12))[1]
    vel(0.0)
    return mem, addr, vel, z


def test_jump_pushes_up_once_per_jump_and_never_while_standing():
    mem, addr, vel, z = jump_setup(3.0)
    extra = mg.jump_extra(3.0)
    assert 1.9 < extra < 2.1                                  # about 2 m of push for 3x
    for t in (0.0, 0.1, 0.2):
        mg.jump_step(mem, t)
    assert z() == 357.5                                       # standing: nothing
    vel(3.26)                                                 # the jump starts
    mg.jump_step(mem, 1.0)
    mg.jump_step(mem, 1.2)
    assert abs(z() - (357.5 + extra / 2)) < 0.01              # ramping up
    mg.jump_step(mem, 1.45)
    assert abs(z() - (357.5 + extra)) < 0.01 and mg.JUMP["cur"] is None
    mg.jump_step(mem, 1.6)                                    # still rising: no second push
    assert abs(z() - (357.5 + extra)) < 0.01
    vel(3.26)
    mg.jump_step(mem, 2.5)                                    # a new jump
    mg.jump_step(mem, 2.95)
    assert abs(z() - (357.5 + 2 * extra)) < 0.01


def test_jump_ignores_fast_bodies_garbage_and_broken_chains():
    mem, addr, vel, z = jump_setup()
    mg.jump_step(mem, 0.0)                                    # first sample, standing
    vel(3.26)                                                 # looks like a jump, but the body moves at 20 m/s
    for i in range(1, 12):
        mem.put(addr, struct.pack("<f", -186.0 + i))          # 1 m every 0.05 s
        mg.jump_step(mem, i * 0.05)
    assert z() == 357.5 and mg.JUMP["cur"] is None            # a car, not a jump: left alone
    mem2, addr2, vel2, z2 = jump_setup()
    vel2(1e9)                                                 # not a velocity
    mg.jump_step(mem2, 0.0)
    assert mg.JUMP["addr"] is None
    mem3, addr3, vel3, z3 = jump_setup()
    mem3.put(mg.JUMP["rcx"] + mg.POS_CHAIN[0], struct.pack("<Q", 0))
    mg.jump_step(mem3, 5.0)                                   # the re-check sees a dead chain
    assert mg.JUMP["addr"] is None
    mg.JUMP["on"] = False


def test_jump_mode_toggles_without_god():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.GOD["on"], mg.JUMP["on"] = False, False
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "jump=on")
        assert "jump: on (4x jump)" in out
        assert mg.JUMP["on"] and not mg.GOD["on"] and mg.JUMP["mult"] == 4.0
        data = json.loads(run_fill(tmp, mem, "status"))
        assert data["modes"]["jump"] is True
        out = run_fill(tmp, mem, "jump=off")
        assert "jump: off" in out and not mg.JUMP["on"]
    mg.JUMP["on"] = False


def test_jump_mode_rejects_bad_values():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.JUMP["on"] = False
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "jump=maybe")
        assert "jump=on" in out and "jump=off" in out
        assert not mg.JUMP["on"]
        run_fill(tmp, mem, "jump=1")
        assert mg.JUMP["on"]
        run_fill(tmp, mem, "jump=0")
        assert not mg.JUMP["on"]
    mg.JUMP["on"] = False


def test_jump_mode_bare_query_reports_state():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.JUMP["on"] = False
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "jump")
        assert "off" in out and "jump=on" in out
        run_fill(tmp, mem, "jump=on")
        out = run_fill(tmp, mem, "jump")
        assert "on (4x jump)" in out
    mg.JUMP["on"] = False


def test_god_mode_no_longer_touches_jump():
    import tempfile
    mem, instr, flag = FakeMemory(SparseMem()), 0x50000, 0x60000
    mem.put(instr - 7, b"\x0f\xb6\x05" + struct.pack("<i", flag - instr))
    mem.put(flag, b"\x00")
    mg.god_instr = None
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.scan_map = {mg.GOD_AOB: [instr]}
    mg.GOD["on"], mg.JUMP["on"] = False, True
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "god=on")
        assert mg.GOD["on"] and mg.JUMP["on"]       # the jump keeps its state
        assert "pulo" not in out
        mg.JUMP["on"] = False
        run_fill(tmp, mem, "god=on")
        assert mg.GOD["on"] and not mg.JUMP["on"]   # and stays off
        run_fill(tmp, mem, "god=off")
        assert not mg.GOD["on"] and not mg.JUMP["on"]
        mem.put(flag, b"\x01")                       # the game already has godmode on
        run_fill(tmp, mem, "god")                    # a query adopts godmode only
        assert mg.GOD["on"] and not mg.JUMP["on"]
    mg.GOD["on"] = mg.JUMP["on"] = False


def test_god_on_does_not_fill_anything_and_off_and_status_do_not_either():
    import tempfile
    mem, instr, flag = FakeMemory(SparseMem()), 0x50000, 0x60000
    mem.put(instr - 7, b"\x0f\xb6\x05" + struct.pack("<i", flag - instr))
    mem.put(flag, b"\x00")
    mg.god_instr = None
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.scan_map = {mg.GOD_AOB: [instr]}
    mg.run_window = lambda pid, m, pend, secs=0: None            # nothing can be captured here
    for lk in mg.LOCKS:
        lk.objs = []
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "god=on")
        assert "god:" in out and mg.GOD["on"]
        for name in ("water", "nitro", "rifle", "health", "thunder", "fuel", "car"):
            assert name + ":" not in out, name                  # godmode alone fills nothing
        for later in ("god=off", "god"):
            out = run_fill(tmp, mem, later)
            assert "water:" not in out and "god:" in out
    mg.GOD["on"] = mg.JUMP["on"] = False


def test_godmode_state_is_adopted_after_a_service_restart():
    mem, instr, flag = FakeMemory(SparseMem()), 0x50000, 0x60000
    mem.put(instr - 7, b"\x0f\xb6\x05" + struct.pack("<i", flag - instr))
    mg.god_instr = None
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.scan_map = {mg.GOD_AOB: [instr]}
    mem.put(flag, b"\x01")
    mg.GOD["on"] = mg.JUMP["on"] = False
    mg.god_sync(1, mem)
    assert mg.GOD["on"] and not mg.JUMP["on"]   # the game has godmode: so do we, but not the jump
    mem.put(flag, b"\x00")
    mg.god_sync(1, mem)
    assert not mg.GOD["on"] and not mg.JUMP["on"]
    mem.put(flag, b"\x07")                                  # not a flag: keep the old state
    mg.set_god(True); mg.set_jump(True); mg.god_sync(1, mem)
    assert mg.GOD["on"] and mg.JUMP["on"]
    mg.GOD["on"] = mg.JUMP["on"] = False


def test_up_refuses_a_broken_chain_and_absurd_coordinates():
    import tempfile
    mem = FakeMemory(SparseMem())
    rcx, addr = build_player(mem)
    mg.run_window = lambda pid, m, pend, secs=0: [setattr(l, "objs", [rcx]) for l in pend]
    with tempfile.TemporaryDirectory() as tmp:
        mem.put(addr, struct.pack("<3f", float("nan"), 1.0, 2.0))
        assert "Max not found" in run_fill(tmp, mem, "up=5")
        mem.put(addr, struct.pack("<3f", 1e9, 1.0, 2.0))
        assert "Max not found" in run_fill(tmp, mem, "up=5")
        mem.put(rcx + mg.POS_CHAIN[0], struct.pack("<Q", 0))                       # dead pointer
        assert "Max not found" in run_fill(tmp, mem, "up=5")
    mg.run_window = lambda pid, m, pend, secs=0: None                              # nothing captured
    with tempfile.TemporaryDirectory() as tmp:
        assert "Max not found" in run_fill(tmp, mem, "pos")


def test_status_running_reports_known_values():
    import tempfile
    real_car_addr = mg.car_addr
    mem = FakeMemory(SparseMem())
    for lk in mg.LOCKS:
        lk.objs = []
    mg.SCRAP.objs = []
    health = next(l for l in mg.LOCKS if l.name == "health")
    hobj = 0x20000
    mem.put(hobj, struct.pack("<II", 0x41289298, 1))
    mem.put(hobj + 0x1C, struct.pack("<f", 800.0))
    health.objs = [hobj]
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    mem.put(0x100, struct.pack("<f", 1.2))
    mem.put(0x100 + 0x38, struct.pack("<I", 0x8D5613DD))
    nitro.objs, nitro.mine, nitro.peak = [0x100], None, 0.0
    clean_nitro(nitro)
    water = next(l for l in mg.LOCKS if l.name == "water")
    wobj = 0x21000
    mem.put(wobj + 8, struct.pack("<I", 8))
    mem.put(wobj + 0xC, struct.pack("<f", 640.0))
    water.objs = [wobj]
    fuel = next(l for l in mg.LOCKS if l.name == "fuel")
    fobj = 0x22000
    mem.put(fobj, struct.pack("<I", 0x5AEFC271))
    mem.put(fobj + 8, struct.pack("<I", 4))
    mem.put(fobj + 0xC, struct.pack("<f", 22.0))
    fuel.objs = [fobj]
    for name, addr, ident, count in (("rifle", 0x23000, 0x33F90C70, 7),
                                     ("shotgun", 0x24000, 0xA83A99C8, 4),
                                     ("thunder", 0x25000, 0xDE7296A9, 0)):
        mem.put(addr, struct.pack("<IH", ident, count))
        next(l for l in mg.LOCKS if l.name == name).objs = [addr]
    mg.car_addr = lambda m: 0x70000
    mem.put(0x70000, struct.pack("<f", 60.0))
    rec = 0x30000
    mem.put(rec, struct.pack("<II", 0x61B297C4, 0) + struct.pack("<I", 0x44) + struct.pack("<f", 51.0))
    mg.SCRAP.objs = [rec]
    mg.GOD["on"], mg.JUMP["on"], mg.FURY["on"] = False, True, False
    mg.AUTO = {"nitro": True, "car": True}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mg.REQ, mg.RES = os.path.join(tmp, "fill"), os.path.join(tmp, "result")
            open(mg.REQ, "w").write("fury=off")
            mg.serve_fill(1, mem)
            data = json.loads(run_fill(tmp, mem, "status"))
        assert data["service"] == "active"
        assert data["game"]["running"] is True and data["game"]["pid"] == 1
        assert data["modes"] == {"god": False, "jump": True, "fury": False, "harpoon": False, "hidden": [], "auto": ["car", "nitro"]}
        assert data["values"]["health"] == {"value": 800.0, "max": 1000.0}
        assert abs(data["values"]["nitro"]["value"] - 1.2) < 1e-6
        assert data["values"]["nitro"]["max"] == 2.0    # the player's object is not known yet: one whole charge and a part
        assert data["values"]["car"] == {"value": 60.0, "max": 100.0}
        assert data["values"]["water"] == {"value": 640.0, "max": 1000.0}
        assert data["values"]["fuel"] == {"value": 22.0, "max": 44.0}
        assert data["values"]["scrap"] == {"value": 51.0, "max": 999999.0}
        assert data["values"]["ammo"] == {
            "rifle": {"value": 7, "max": 99},
            "shotgun": {"value": 4, "max": 99}}    # the Thunderpoon holds nothing: not owned
        assert data["last_result"] == "fury: continuous mode off"
    finally:
        mg.car_addr = real_car_addr
        mg.GOD["on"], mg.JUMP["on"] = False, False
        for lk in mg.LOCKS:
            lk.objs = []
        mg.SCRAP.objs = []


def test_ammo_target_is_99_for_every_weapon():
    # the game does not clamp the bag: 99 was written and kept (the belt tops out at 7/15/15)
    assert mg.AMMO_MAX == {"shotgun": 99, "rifle": 99, "thunder": 99}
    for lk in mg.LOCKS:
        if lk.name in mg.AMMO_MAX:
            assert lk.fill == lk.full == lk.trigger == mg.AMMO_MAX[lk.name]
    mem = FakeMemory(SparseMem())
    rifle = next(l for l in mg.LOCKS if l.name == "rifle")
    obj = 0x23000
    mem.put(obj, struct.pack("<IH", 0x33F90C70, 150))     # above the target: shown, not adopted
    rifle.objs = [obj]
    try:
        got = mg.status_payload(1, mem)["values"]["ammo"]["rifle"]
        assert got == {"value": 150, "max": 99}
        assert rifle.fill == 99
    finally:
        rifle.objs = []


def test_status_scans_for_scrap_when_unknown_and_backs_off():
    import tempfile
    mem = FakeMemory(SparseMem())
    rec = 0x30000
    mem.put(rec, struct.pack("<II", 0x61B297C4, 0) + struct.pack("<I", 0x44) + struct.pack("<f", 77.0))
    calls = []
    real_scan, real_now = mg.scan_objects, mg.time.time
    mg.scan_objects = lambda pid, m, lk: calls.append(lk.name) or [rec]
    mg.SCRAP.objs, mg.SCRAP.next_try = [], 0.0
    clock = [1000.0]
    mg.time.time = lambda: clock[0]
    try:
        assert mg.status_payload(1, mem)["values"]["scrap"]["value"] == 77.0
        mg.SCRAP.objs = []                      # lost again: waits before scanning anew
        mg.status_payload(1, mem)
        assert calls == ["scrap"]
        clock[0] += 31
        mg.status_payload(1, mem)
        assert calls == ["scrap", "scrap"]
    finally:
        mg.scan_objects, mg.time.time = real_scan, real_now
        mg.SCRAP.objs, mg.SCRAP.next_try = [], 0.0


def test_fuel_is_found_by_scan_and_its_max_follows_the_game_peak():
    mem = FakeMemory(SparseMem())
    fobj = 0x22000
    mem.put(fobj, struct.pack("<I", 0x5AEFC271))
    mem.put(fobj + 8, struct.pack("<I", 4))
    mem.put(fobj + 0xC, struct.pack("<f", 48.5))
    fuel = next(l for l in mg.LOCKS if l.name == "fuel")
    assert fuel.fp == {8: 4} and fuel.scan_fp == {0: (0x5AEFC271, 0x07CDE9F2, 0xC016F8DB), 8: 4} and fuel.scan is True
    fuel.objs, fuel.full, fuel.next_look = [], 44.0, 0.0
    calls = []
    real_scan = mg.scan_objects
    mg.scan_objects = lambda pid, m, lk: calls.append(lk.name) or (
        [fobj] if lk.name == "fuel" else [])
    mg.SCRAP.objs, mg.SCRAP.next_try = [], 1e18
    try:
        got = mg.status_payload(1, mem)["values"]["fuel"]
        assert got["value"] == 48.5 and got["max"] == 48.5   # above the old 44
        mem.put(fobj + 0xC, struct.pack("<f", 30.0))
        got = mg.status_payload(1, mem)["values"]["fuel"]
        assert got["value"] == 30.0 and got["max"] == 48.5   # the peak stays
        assert fuel.full == 48.5
        assert calls.count("fuel") == 1                       # known now: no rescan
    finally:
        mg.scan_objects = real_scan
        fuel.objs, fuel.full, fuel.next_look = [], 44.0, 0.0
        mg.SCRAP.objs, mg.SCRAP.next_try = [], 0.0


def test_nitro_max_follows_the_charges_this_save_reaches():
    mem = FakeMemory(SparseMem())
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    obj = 0x100
    mem.put(obj + 0x38, struct.pack("<I", 0x8D5613DD))
    nitro.objs, nitro.mine, nitro.peak = [obj], None, 0.0
    clean_nitro(nitro)

    def read(value):
        mem.put(obj, struct.pack("<f", value))
        return mg.status_payload(1, mem)["values"]["nitro"]
    try:
        assert read(3.0) == {"value": 3.0, "max": 3.0}      # three charges, not four
        assert read(2.0)["max"] == 3.0                      # the boost is used: this object is the player's
        assert read(1.5) == {"value": 1.5, "max": 3.0}      # the peak stays
        assert read(3.4)["max"] == 3.0                      # a part charge does not add a whole one
        assert read(2.6)["max"] == 3.0
    finally:
        nitro.objs, nitro.mine, nitro.peak = [], None, 0.0
        clean_nitro(nitro)


def test_nitro_refills_only_to_the_capacity_the_game_showed():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.peak = 0.0
    lk.objs = [0x100]
    mem.put(0x100, 2.0)                  # idle at full: two charges
    try:
        mg.apply_locks(mem, True)
        mem.put(0x100, 1.0)              # the player uses one: this object is theirs
        mg.apply_locks(mem, True)
        assert lk.peak == 2.0 and mem.get(0x100) == 2.0
        mem.put(0x100, 0.5)
        mg.apply_locks(mem, True)
        assert mem.get(0x100) == 2.0     # never the fixed 4
    finally:
        lk.peak = 0.0
        lk.objs, lk.mine = [], None
        clean_nitro(lk)


def test_other_vehicles_never_set_the_capacity_or_get_written():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.peak = 0.0
    lk.objs = [0x100, 0x200, 0x300]
    mem.put(0x100, 3.0)                  # the player: three charges
    mem.put(0x200, 5.0)                  # another vehicle with a bigger boost
    mem.put(0x300, 1.0)                  # another vehicle, part spent
    try:
        mg.apply_locks(mem, True)
        mem.put(0x100, 2.0)              # only the player's charge falls
        mg.apply_locks(mem, True)
        assert lk.mine == 0x100 and lk.peak == 3.0       # not 5
        assert mem.get(0x100) == 3.0
        assert mem.get(0x200) == 5.0 and mem.get(0x300) == 1.0   # nothing written to others
    finally:
        lk.peak = 0.0
        lk.objs, lk.mine = [], None
        clean_nitro(lk)


def test_nothing_is_written_until_the_players_object_was_seen_dropping():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.peak = 0.0
    lk.objs = [0x100, 0x200]
    mem.put(0x100, 3.0)
    mem.put(0x200, 5.0)
    try:
        for _ in range(3):
            mg.apply_locks(mem, True)
        assert not mg.mine_confirmed(lk)
        assert mem.get(0x100) == 3.0 and mem.get(0x200) == 5.0
    finally:
        lk.peak = 0.0
        lk.objs, lk.mine = [], None
        clean_nitro(lk)


def test_the_object_that_drops_most_often_is_the_players():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.peak = 0.0
    lk.objs = [0x100, 0x200]
    try:
        for step in range(4):
            mem.put(0x100, 3.0)
            mem.put(0x200, 5.0)
            mg.update_mine(mem, lk)
            mem.put(0x100, 2.0)                       # the player boosts every round
            if step == 0:
                mem.put(0x200, 4.0)                   # the other one only once
            mg.update_mine(mem, lk)
        assert lk.mine == 0x100 and lk.drops[0x100] > lk.drops[0x200]
        assert lk.peak == 3.0
    finally:
        lk.peak = 0.0
        lk.objs, lk.mine = [], None
        clean_nitro(lk)


def test_manual_nitro_fill_uses_the_capacity_not_four():
    import tempfile
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.objs, lk.peak = [0x100], 0.0
    player_boosts(lk, mem, 0x100, full=2.0)      # two charges, and the player's object is known
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mem.put(0x100, 0.4)
            assert "0.4 -> 2" in run_fill(tmp, mem, "nitro")
            assert mem.get(0x100) == 2.0
            lk.drops = {}                        # nothing proves which object is the player's
            mem.put(0x100, 0.4)
            assert "capacity unknown" in run_fill(tmp, mem, "nitro")
            assert abs(mem.get(0x100) - 0.4) < 1e-6
    finally:
        lk.peak, lk.objs, lk.mine = 0.0, [], None


def test_fuel_scan_accepts_every_known_id_and_a_capture_keeps_the_loose_guard():
    mem = FakeMemory(SparseMem())
    fuel = next(l for l in mg.LOCKS if l.name == "fuel")
    assert fuel.fp == {8: 4}                        # a ptrace capture only needs the stat type
    ids = (0x07CDE9F2, 0x5AEFC271, 0xC016F8DB, 0x11111111)
    for n, ident in enumerate(ids):
        addr = 0x22000 + n * 0x1000
        mem.put(addr, struct.pack("<I", ident))
        mem.put(addr + 8, struct.pack("<I", 4))
        mem.put(addr + 0xC, struct.pack("<f", 40.0))
        assert mg.fp_ok(mem, fuel.fp, addr)         # the capture guard takes any type 4 record
        known = ident != 0x11111111
        assert mg.fp_ok(mem, fuel.scan_fp, addr) == known   # the scan wants a known id
        assert mg.obj_ok(mem, fuel, addr) == known          # and so does every write


def test_fuel_learns_the_id_of_a_record_it_captured():
    mem = FakeMemory(SparseMem())
    fuel = next(l for l in mg.LOCKS if l.name == "fuel")
    before = fuel.scan_fp[0]
    try:
        rec = 0x26000
        mem.put(rec, struct.pack("<I", 0x0BADF00D))
        mem.put(rec + 8, struct.pack("<I", 4))
        mem.put(rec + 0xC, struct.pack("<f", 41.0))
        assert not mg.fp_ok(mem, fuel.scan_fp, rec)
        assert not mg.obj_ok(mem, fuel, rec)        # not writable until it is learned
        assert mg.learn_scan_id(mem, fuel, rec) is True
        assert mg.fp_ok(mem, fuel.scan_fp, rec)     # the next scan finds it
        assert mg.obj_ok(mem, fuel, rec)
        assert mg.learn_scan_id(mem, fuel, rec) is False   # already known: nothing to add
        junk = 0x27000                              # a stale record: its value is not a fuel level
        mem.put(junk, struct.pack("<I", 0x0DEADBEE))
        mem.put(junk + 8, struct.pack("<I", 4))
        mem.put(junk + 0xC, struct.pack("<f", 7e31))
        assert mg.learn_scan_id(mem, fuel, junk) is False
        zero = 0x28000                              # id 0 is never learned
        mem.put(zero + 8, struct.pack("<I", 4))
        mem.put(zero + 0xC, struct.pack("<f", 40.0))
        assert mg.learn_scan_id(mem, fuel, zero) is False
        water = next(l for l in mg.LOCKS if l.name == "water")
        assert mg.learn_scan_id(mem, water, rec) is False   # only locks that opt in learn
    finally:
        fuel.scan_fp[0] = before


def test_water_is_found_by_its_stat_record_and_still_guarded_for_captures():
    mem = FakeMemory(SparseMem())
    water = next(l for l in mg.LOCKS if l.name == "water")
    assert water.scan is True and water.scan_fp == {0: 0xC5326494, 8: 8}
    assert water.fp == {8: 8}                       # a ptrace capture keeps the loose guard
    rec = 0x25000
    mem.put(rec, struct.pack("<II", 0xC5326494, 0x113B) + struct.pack("<I", 8) + struct.pack("<f", 500.0))
    other = 0x26000                                  # same type, another stat: not the water
    mem.put(other, struct.pack("<II", 0x12345678, 0) + struct.pack("<I", 8) + struct.pack("<f", 500.0))
    assert mg.fp_ok(mem, water.scan_fp, rec) and not mg.fp_ok(mem, water.scan_fp, other)
    assert mg.obj_ok(mem, water, rec) and mg.obj_ok(mem, water, other)
    water.objs = [rec]
    try:
        got = mg.status_payload(1, mem)["values"]["water"]
        assert got == {"value": 500.0, "max": 1000.0}
    finally:
        water.objs = []


def test_status_shows_health_above_1000_and_keeps_that_as_the_max():
    mem = FakeMemory(SparseMem())
    health = next(l for l in mg.LOCKS if l.name == "health")
    hobj = 0x27000
    mem.put(hobj, struct.pack("<II", 0x41289298, 1))
    mem.put(hobj + 0x1C, struct.pack("<f", 1300.0))
    health.objs = [hobj]
    mg.HEALTH_PEAK[0] = 1000.0
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    try:
        assert mg.status_payload(1, mem)["values"]["health"] == {"value": 1300.0, "max": 1300.0}
        mem.put(hobj + 0x1C, struct.pack("<f", 650.0))
        assert mg.status_payload(1, mem)["values"]["health"] == {"value": 650.0, "max": 1300.0}
        mg.HEALTH_PEAK[0] = 1000.0                   # a restart: the peak comes back from disk
        mg.load_health_peak()
        assert mg.HEALTH_PEAK[0] == 1300.0
    finally:
        health.objs = []
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_automatic_health_scales_with_the_remembered_peak():
    mem, lk, obj = _heal_world(1175.0)                  # just above 90% of 1300 (1170): not below yet
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    mg.HEALTH_PEAK[0] = 1300.0
    mg.GOD["on"] = False
    mg.AUTO = {"heal": True}
    try:
        mg.heal_step(mem, now=100.0)
        assert not mg.HEAL["active"]
        mem.put(obj + 0x1C, struct.pack("<f", 973.0))   # the reported case: 75% of 1300
        mg.heal_step(mem, now=100.0)
        assert mg.HEAL["active"]
        mg.heal_step(mem, now=101.0)
        assert abs(_heal_val(mem, obj) - (973.0 + mg.HEAL_RATE * 1.3)) < 1e-2
    finally:
        lk.objs = []
        mg.HEAL.update(active=False, last=None)
        mg.AUTO = {}
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_fill_health_goes_to_the_remembered_peak_not_to_1000():
    mem, lk, obj = _heal_world(1000.0)                   # 56% of a 1797 bar after Longevity
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    mg.HEALTH_PEAK[0] = 1797.0
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "health")
        assert "1000 -> 1797" in out, out
        assert _heal_val(mem, obj) == 1797.0
        with tempfile.TemporaryDirectory() as tmp:
            assert "already full (1797)" in run_fill(tmp, mem, "health")
        assert _heal_val(mem, obj) == 1797.0
    finally:
        lk.objs = []
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_fill_health_never_lowers_a_bar_that_is_above_the_remembered_peak():
    mem, lk, obj = _heal_world(2300.0)                   # a new high the peak has not seen yet
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    mg.HEALTH_PEAK[0] = 1000.0
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "health")
        assert "already full (2300)" in out, out
        assert _heal_val(mem, obj) == 2300.0 and mg.HEALTH_PEAK[0] == 2300.0
    finally:
        lk.objs = []
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


class ClampMemory(FakeMemory):
    """Like the game: a health above the bar is cut back to it on the next look."""
    def __init__(self, f, obj, bar):
        super().__init__(f)
        self._obj, self._bar = obj, bar
    def read(self, addr, n):
        if addr == self._obj + 0x1C and n == 4:
            v = struct.unpack("<f", super().read(addr, 4))[0]
            if v > self._bar:
                super().write(addr, struct.pack("<f", self._bar))
        return super().read(addr, n)


def _clamp_world(value, bar):
    sp = SparseMem()
    obj = 0x21000
    mem = ClampMemory(sp, obj, bar)
    mem.put(obj, struct.pack("<II", 0x41289298, 1))
    mem.put(obj + 0x1C, struct.pack("<f", value))
    lk = next(l for l in mg.LOCKS if l.name == "health")
    lk.objs = [obj]
    return mem, lk, obj


def test_health_probe_learns_the_max_from_the_game_clamp_and_keeps_the_health():
    mem, lk, obj = _clamp_world(1500.0, 2000.0)
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    real_wait, mg.PROBE_WAIT[:] = list(mg.PROBE_WAIT), [0.0, 3]
    mg.HEALTH_PEAK[0] = 4000.0                            # a poisoned peak from an older run
    try:
        assert mg.calibrate_health(mem, lk, obj) == 2000.0
        assert mg.HEALTH_PEAK[0] == 2000.0
        assert _heal_val(mem, obj) == 1500.0              # the Max's own health is put back
        assert mg.status_payload(1, mem)["values"]["health"] == {"value": 1500.0, "max": 2000.0}
    finally:
        lk.objs = []
        mg.PROBE_WAIT[:] = real_wait
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_health_probe_brings_the_peak_down_for_a_save_without_the_upgrade():
    mem, lk, obj = _clamp_world(1000.0, 1000.0)
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    real_wait, mg.PROBE_WAIT[:] = list(mg.PROBE_WAIT), [0.0, 3]
    mg.HEALTH_PEAK[0] = 2000.0
    try:
        assert mg.calibrate_health(mem, lk, obj) == 1000.0
        assert mg.status_payload(1, mem)["values"]["health"] == {"value": 1000.0, "max": 1000.0}
    finally:
        lk.objs = []
        mg.PROBE_WAIT[:] = real_wait
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_health_probe_gives_up_when_the_game_never_clamps():
    mem, lk, obj = _heal_world(1200.0)                    # plain memory: no clamp
    real_file, mg.PEAK_FILE = mg.PEAK_FILE, os.path.join(tempfile.mkdtemp(), "peak")
    real_wait, mg.PROBE_WAIT[:] = list(mg.PROBE_WAIT), [0.0, 3]
    mg.HEALTH_PEAK[0] = 1500.0
    try:
        assert mg.calibrate_health(mem, lk, obj) is None
        assert mg.HEALTH_PEAK[0] == 1500.0 and _heal_val(mem, obj) == 1200.0
    finally:
        lk.objs = []
        mg.PROBE_WAIT[:] = real_wait
        mg.HEALTH_PEAK[0] = 1000.0
        mg.PEAK_FILE = real_file


def test_nitro_is_not_written_while_the_capacity_is_unknown():
    lk, mem = nitro(), FakeMemory(FakeMem())
    lk.peak = 0.0
    lk.objs = [0x100]
    mem.put(0x100, 0.5)
    try:
        mg.apply_locks(mem, True)
        assert mem.get(0x100) == 0.5
    finally:
        lk.objs, lk.mine = [], None
        clean_nitro(lk)


def test_status_rescans_scrap_when_the_known_records_are_gone():
    mem = FakeMemory(SparseMem())
    old, new = 0x30000, 0x31000
    mem.put(new, struct.pack("<II", 0x61B297C4, 0) + struct.pack("<I", 0x44) + struct.pack("<f", 119.0))
    real_scan, real_now = mg.scan_objects, mg.time.time
    mg.scan_objects = lambda pid, m, lk: [new] if lk.name == "scrap" else []
    mg.time.time = lambda: 5000.0
    mg.SCRAP.objs, mg.SCRAP.next_try = [old], 0.0      # stale: another save was loaded
    try:
        assert mg.status_payload(1, mem)["values"]["scrap"]["value"] == 119.0
    finally:
        mg.scan_objects, mg.time.time = real_scan, real_now
        mg.SCRAP.objs, mg.SCRAP.next_try = [], 0.0


def test_status_omits_bad_values_and_writes_nothing():
    import tempfile
    mem = FakeMemory(FakeMem())
    for lk in mg.LOCKS:
        lk.objs = []
    mg.SCRAP.objs = []
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    mem.put(0x100, 0.0)
    struct.pack_into("<I", mem._f.buf, 0x100, 3)   # integer 3 read as a float
    nitro.objs, nitro.mine = [0x100], None
    mg.GOD["on"], mg.JUMP["on"], mg.FURY["on"] = False, False, False
    mg.AUTO = {"nitro": True}
    def no_car(m):
        raise OSError("no car")
    real_car_addr = mg.car_addr
    mg.car_addr = no_car
    try:
        before = bytes(mem._f.buf)
        with tempfile.TemporaryDirectory() as tmp:
            data = json.loads(run_fill(tmp, mem, "status"))
        assert data["values"] == {}
        assert bytes(mem._f.buf) == before
        assert data["modes"]["auto"] == ["nitro"]
    finally:
        mg.car_addr = real_car_addr
        for lk in mg.LOCKS:
            lk.objs = []
        nitro.mine = None


def test_status_with_game_closed_and_other_commands_wait():
    import tempfile
    mg.AUTO = {"nitro": True}
    mg.LAST_RESULT = None
    with tempfile.TemporaryDirectory() as tmp:
        mg.REQ, mg.RES = os.path.join(tmp, "fill"), os.path.join(tmp, "result")
        open(mg.REQ, "w").write("status")
        mg.serve_fill(None, None)
        data = json.loads(open(mg.RES).read())
        assert data["service"] == "active"
        assert data["game"]["running"] is False and data["game"]["pid"] is None
        assert data["values"] == {}
        assert data["modes"]["auto"] == ["nitro"]
        assert "last_result" not in data
        open(mg.REQ, "w").write("water")
        mg.serve_fill(None, None)
        assert "closed" in open(mg.RES).read()


def test_auto_sets_and_clears_at_runtime():
    import tempfile
    mem = FakeMemory(SparseMem())
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    mem.put(0x100, struct.pack("<f", 1.2))
    mem.put(0x100 + 0x38, struct.pack("<I", 0x8D5613DD))
    nitro.objs, nitro.mine = [0x100], None
    for lk in mg.LOCKS:
        if lk is not nitro:
            lk.objs = []
    mg.GOD["on"] = False
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "auto=nitro,car")
        assert out.strip() == "auto: on for nitro car"
        assert mg.AUTO == {"nitro": True, "car": True}
        data = json.loads(run_fill(tmp, mem, "status"))
        assert data["modes"]["auto"] == ["car", "nitro"]
        out = run_fill(tmp, mem, "auto=off")
        assert "auto: off" in out
        assert mg.AUTO == {}
        mg.apply_locks(mem, True)
        assert abs(struct.unpack("<f", mem.read(0x100, 4))[0] - 1.2) < 1e-6
    nitro.objs, nitro.mine = [], None


def test_auto_rejects_unknown_and_keeps_old():
    import tempfile
    mem = FakeMemory(SparseMem())
    mg.AUTO = {"nitro": True}
    with tempfile.TemporaryDirectory() as tmp:
        out = run_fill(tmp, mem, "auto=nitro,banana")
        assert "banana" in out and "unknown" in out
        assert mg.AUTO == {"nitro": True}
        out = run_fill(tmp, mem, "auto=")
        assert "give names" in out
        assert mg.AUTO == {"nitro": True}


def test_auto_survives_game_restart():
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    mg.AUTO = {"nitro": True, "car": True}
    mg.GOD["on"], mg.JUMP["on"], mg.FURY["on"] = True, True, True
    nitro.objs = [0x100]
    mg.reset_run_state()
    assert mg.AUTO == {"nitro": True, "car": True}
    assert mg.GOD["on"] is False and mg.JUMP["on"] is False and mg.FURY["on"] is False
    assert nitro.objs == []
    mg.GOD["on"] = mg.JUMP["on"] = mg.FURY["on"] = False


def test_status_reports_the_game_build_and_whether_it_is_supported():
    mem = FakeMemory(SparseMem())
    real = mg.SUPPORTED_BUILDS
    mg.BUILD_CACHE.clear()
    try:
        mg.SUPPORTED_BUILDS = {"1:00000001"}
        game = mg.status_payload(7, mem)["game"]
        assert game == {"running": True, "pid": 7, "build": "1:00000001",
                        "supported": True}
        mg.BUILD_CACHE.clear()
        mg.SUPPORTED_BUILDS = {"9:00000009"}
        assert mg.status_payload(7, mem)["game"]["supported"] is False
        closed = mg.status_payload(None, None)["game"]
        assert closed == {"running": False, "pid": None, "build": None,
                          "supported": None}
    finally:
        mg.SUPPORTED_BUILDS = real
        mg.BUILD_CACHE.clear()


def test_fresh_status_scans_every_scan_lock_now():
    mem = FakeMemory(SparseMem())
    health = next(l for l in mg.LOCKS if l.name == "health")
    hobj = 0x20000
    mem.put(hobj, struct.pack("<II", 0x41289298, 1))
    mem.put(hobj + 0x1C, struct.pack("<f", 934.0))
    real_scan = mg.scan_objects
    mg.scan_objects = lambda pid, m, lk: [hobj] if lk.name == "health" else []
    health.objs, health.next_scan, health.scan_gap = [], 1e18, mg.SCAN_MAX
    mg.SCRAP.objs, mg.SCRAP.next_try = [], 1e18
    try:
        assert "health" not in mg.status_payload(1, mem)["values"]   # backoff: no scan
        got = mg.status_payload(1, mem, fresh=True)["values"]["health"]
        assert got == {"value": 934.0, "max": 1000.0}
    finally:
        mg.scan_objects = real_scan
        health.objs, health.next_scan, health.scan_gap = [], 0.0, mg.SCAN_GAP
        mg.SCRAP.objs, mg.SCRAP.next_try = [], 0.0


def test_status_fresh_request_is_a_read_only_status():
    import tempfile
    mem = FakeMemory(SparseMem())
    with tempfile.TemporaryDirectory() as tmp:
        data = json.loads(run_fill(tmp, mem, "status=fresh"))
    assert data["service"] == "active" and "values" in data


def test_nitro_status_prefers_the_charged_object_over_idle_ones():
    mem = FakeMemory(SparseMem())
    nitro = next(l for l in mg.LOCKS if l.name == "nitro")
    for addr, value in ((0x100, 0.0), (0x200, 3.0), (0x300, 0.0)):
        mem.put(addr, struct.pack("<f", value))
        mem.put(addr + 0x38, struct.pack("<I", 0x8D5613DD))
    nitro.objs, nitro.mine, nitro.peak = [0x100, 0x200, 0x300], None, 0.0
    clean_nitro(nitro)
    try:
        got = mg.status_payload(1, mem)["values"]["nitro"]
        assert got["value"] == 3.0
    finally:
        nitro.objs, nitro.mine, nitro.peak = [], None, 0.0
        clean_nitro(nitro)


def test_ammo_table_is_found_by_its_neighbours_and_read_without_tracing():
    mem = FakeMemory(SparseMem())
    base = 0x80000000
    mem.put(base, bytes(0x400))
    ids = {"shotgun": 0xA83A99C8, "thunder": 0xDE7296A9, "other": 0x97F610E7,
           "rifle": 0x33F90C70}

    def table(at, counts):
        for k, (name, count) in enumerate(counts):
            mem.put(at + 8 * k, struct.pack("<IHH", ids[name], count, 1))
    table(base + 0x100, [("shotgun", 3), ("thunder", 7), ("other", 0), ("rifle", 9)])
    table(base + 0x200, [("shotgun", 0), ("thunder", 0), ("other", 0), ("rifle", 0)])
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x400, "rw-p")]
    locks = {n: next(l for l in mg.LOCKS if l.name == n) for n in mg.AMMO_NAMES}
    for lk in locks.values():
        lk.objs, lk.next_look = [], 0.0
    try:
        found = mg.scan_ammo_table(1, mem)
        assert found == {"shotgun": base + 0x100, "thunder": base + 0x108,
                         "rifle": base + 0x118}          # the all-zero copy is ignored
        got = mg.status_payload(1, mem, fresh=True)["values"]["ammo"]
        assert got["rifle"]["value"] == 9 and got["shotgun"]["value"] == 3
        assert got["thunder"]["value"] == 7
        assert got["rifle"]["max"] == 99 and got["thunder"]["max"] == 99
    finally:
        for lk in locks.values():
            lk.objs, lk.next_look = [], 0.0


def _weapon_world():
    """Fake heap with the ammo table, the shotgun and rifle objects, and decoys."""
    mem = FakeMemory(SparseMem())
    base = 0x80000000
    mem.put(base, bytes(0x4000))
    ids = {"shotgun": 0xA83A99C8, "thunder": 0xDE7296A9, "other": 0x97F610E7,
           "rifle": 0x33F90C70}
    for k, (name, count) in enumerate([("shotgun", 5), ("thunder", 15), ("other", 0), ("rifle", 11)]):
        mem.put(base + 0x100 + 8 * k, struct.pack("<IHH", ids[name], count, 1))

    def data(at, weapon, cap):
        mem.put(at + 0x30C, struct.pack("<I", ids[weapon]))
        mem.put(at + 0x2C8, struct.pack("<f", cap))

    def weapon(at, to_data, loaded):
        mem.put(at + 0x370, struct.pack("<I", loaded))
        mem.put(at + 0x3E0, struct.pack("<Q", to_data))
    return mem, base, data, weapon


def test_weapon_objects_add_the_loaded_count_without_equipping_anything():
    mem, base, data, weapon = _weapon_world()
    data(base + 0x1000, "shotgun", 3.0)
    weapon(base + 0x2000, base + 0x1000, 2)             # the shotgun object: 2 in the weapon
    data(base + 0x1800, "rifle", 4.0)
    weapon(base + 0x2800, base + 0x1800, 4)
    data(base + 0x3000, "rifle", 3.0)                   # a decoy data block nobody points at
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x4000, "rw-p")]
    locks = {n: next(l for l in mg.LOCKS if l.name == n) for n in mg.AMMO_NAMES}

    def reset():
        for lk in locks.values():
            lk.objs, lk.next_look = [], 0.0
        mg.AMMO_OBJ.update(pid=None, objs={}, next_scan=0.0)
    reset()
    try:
        got = mg.status_payload(1, mem, fresh=True)["values"]["ammo"]
        assert got["shotgun"]["value"] == 5 and got["shotgun"]["loaded"] == 2
        assert got["shotgun"]["cap"] == 3
        assert got["rifle"]["loaded"] == 4 and got["rifle"]["cap"] == 4
        assert "loaded" not in got["thunder"]           # no object for the Thunderpoon
        mem.put(base + 0x2000 + 0x370, struct.pack("<I", 1))   # a shot: read live, no rescan
        assert mg.status_payload(1, mem)["values"]["ammo"]["shotgun"]["loaded"] == 1
    finally:
        reset()


def test_ammo_target_is_the_real_total_so_the_bag_is_99_minus_what_is_loaded():
    import tempfile
    mem, base, data, weapon = _weapon_world()
    data(base + 0x1000, "shotgun", 3.0)
    weapon(base + 0x2000, base + 0x1000, 2)                # 2 loaded of 3
    data(base + 0x1800, "rifle", 4.0)
    weapon(base + 0x2800, base + 0x1800, 3)                # one shot fired: 3 loaded of 4
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x4000, "rw-p")]
    locks = {n: next(l for l in mg.LOCKS if l.name == n) for n in mg.AMMO_NAMES}

    def reset():
        for lk in locks.values():
            lk.objs, lk.next_look = [], 0.0
        mg.AMMO_OBJ.update(pid=None, objs={}, next_scan=0.0)
        mg.AMMO_SEEN["names"].clear()

    def bag():
        return {n: struct.unpack("<H", mem.read(lk.objs[0] + 4, 2))[0] for n, lk in locks.items()}
    reset()
    try:
        got = mg.status_payload(1, mem, fresh=True)["values"]["ammo"]
        assert (got["shotgun"]["max"], got["rifle"]["max"], got["thunder"]["max"]) == (97, 96, 99)
        with tempfile.TemporaryDirectory() as tmp:
            run_fill(tmp, mem, "shotgun rifle thunder")
        assert bag() == {"shotgun": 97, "rifle": 96, "thunder": 99}, bag()      # bag + loaded = 99
        mem.put(base + 0x2800 + 0x370, struct.pack("<I", 2))                     # another shot
        with tempfile.TemporaryDirectory() as tmp:
            run_fill(tmp, mem, "rifle")
        assert bag()["rifle"] == 97                                              # still 99 in total
        assert mg.ammo_bag_target(mem, "thunder") == 99 and mg.ammo_bag_target(mem, "shotgun") == 97
    finally:
        reset()


def test_weapon_object_is_dropped_when_it_is_reused_and_state_resets_with_the_game():
    mem, base, data, weapon = _weapon_world()
    data(base + 0x1000, "shotgun", 3.0)
    weapon(base + 0x2000, base + 0x1000, 3)
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x4000, "rw-p")]
    locks = {n: next(l for l in mg.LOCKS if l.name == n) for n in mg.AMMO_NAMES}
    for lk in locks.values():
        lk.objs, lk.next_look = [], 0.0
    mg.AMMO_OBJ.update(pid=None, objs={}, next_scan=0.0)
    try:
        assert mg.status_payload(1, mem, fresh=True)["values"]["ammo"]["shotgun"]["loaded"] == 3
        mem.put(base + 0x2000 + 0x3E0, struct.pack("<Q", 0))    # the object was reused
        got = mg.status_payload(1, mem)["values"]["ammo"]["shotgun"]
        assert "loaded" not in got                      # stale data is never shown
        mg.status_payload(2, mem)                       # another game process
        assert mg.AMMO_OBJ["pid"] == 2 and mg.AMMO_OBJ["objs"] == {}
    finally:
        mg.AMMO_OBJ.update(pid=None, objs={}, next_scan=0.0)
        for lk in locks.values():
            lk.objs, lk.next_look = [], 0.0


MAP_PTR, MAP_VT = 0x1417F7F20, 0x1412637A0


def _map_world(types_and_flags):
    """Fake heap with the map icon manager and one element per (type, flags) given."""
    mem = FakeMemory(SparseMem())
    mgr, base = 0x817D3E00, 0x9DB761E0
    mem.put(MAP_PTR, struct.pack("<Q", mgr))
    mem.put(mgr, struct.pack("<QI", base, len(types_and_flags)))
    for i, (typ, flags) in enumerate(types_and_flags):
        e = base + i * 0xD0
        mem.put(e, bytes(0xD0))
        mem.put(e, struct.pack("<Q", MAP_VT))
        mem.put(e + 0x60, bytes([typ]))
        mem.put(e + 0xC9, bytes([flags]))
    return mem, base


def _flags(mem, base, i):
    return mem.read(base + i * 0xD0 + 0xC9, 1)[0]


def _map_reset():
    mg.MAP.update(hidden=set(), held={}, next=0.0, file=None, pid=None, loaded=None)


def test_map_hides_every_marker_of_the_chosen_types_and_nothing_else():
    mem, base = _map_world([(0x09, 0x67), (0x09, 0x65), (0x4A, 0x77), (0x3E, 0x67)])
    _map_reset()
    try:
        mg.MAP["hidden"] = {"scarecrow"}
        assert mg.map_apply(mem) == 1
        assert _flags(mem, base, 0) == 0x65              # bit 1 cleared, other bits kept
        assert _flags(mem, base, 1) == 0x65              # was not revealed: left alone
        assert _flags(mem, base, 2) == 0x77 and _flags(mem, base, 3) == 0x67
        mg.MAP["hidden"] = {"scarecrow", "deathrun"}
        assert mg.map_apply(mem) == 1 and _flags(mem, base, 2) == 0x75
    finally:
        _map_reset()


def test_map_show_restores_only_what_the_service_hid():
    mem, base = _map_world([(0x09, 0x67), (0x09, 0x65)])
    _map_reset()
    try:
        mg.MAP["hidden"] = {"scarecrow"}
        mg.map_apply(mem)
        mg.MAP["hidden"] = set()
        mg.map_apply(mem)
        assert _flags(mem, base, 0) == 0x67              # revealed before: shown again
        assert _flags(mem, base, 1) == 0x65              # never revealed: still hidden
        assert mg.MAP["held"] == {}
    finally:
        _map_reset()


def test_map_hides_again_when_the_game_shows_a_marker_and_keeps_the_first_original():
    mem, base = _map_world([(0x09, 0x67)])
    _map_reset()
    try:
        mg.MAP["hidden"] = {"scarecrow"}
        mg.map_apply(mem)
        mem.write(base + 0xC9, bytes([0x67]))            # the game reveals it again
        assert mg.map_apply(mem) == 1 and _flags(mem, base, 0) == 0x65
        mg.MAP["hidden"] = set()
        mg.map_apply(mem)
        assert _flags(mem, base, 0) == 0x67
    finally:
        _map_reset()


def test_map_only_touches_elements_that_pass_the_checks():
    mem, base = _map_world([(0x09, 0x67), (0x09, 0x67), (0x09, 0x67)])
    mem.put(base + 0xD0, struct.pack("<Q", 0x1234))     # not a map icon (wrong vtable)
    mem.put(base + 2 * 0xD0 + 0xC8, bytes([1]))         # has the override byte set
    _map_reset()
    try:
        mg.MAP["hidden"] = {"scarecrow"}
        assert mg.map_apply(mem) == 1
        assert _flags(mem, base, 1) == 0x67 and _flags(mem, base, 2) == 0x67
        bad = FakeMemory(SparseMem())                    # manager missing or implausible
        assert mg.map_apply(bad) == 0
        mem.put(0x817D3E00, struct.pack("<QI", base, 10 ** 7))
        assert mg.map_apply(mem) == 0
    finally:
        _map_reset()


def test_map_forgets_a_marker_whose_memory_was_reused():
    mem, base = _map_world([(0x09, 0x67)])
    _map_reset()
    try:
        mg.MAP["hidden"] = {"scarecrow"}
        mg.map_apply(mem)
        mem.put(base, struct.pack("<Q", 0))              # the array was freed and reused
        mem.write(base + 0xC9, bytes([0x66]))
        mg.MAP["hidden"] = set()
        mg.map_apply(mem)
        assert _flags(mem, base, 0) == 0x66 and mg.MAP["held"] == {}
    finally:
        _map_reset()


def test_hide_command_sets_the_types_and_reports_the_state():
    import tempfile
    mem, base = _map_world([(0x09, 0x67), (0x4A, 0x67)])
    _map_reset()
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "hide=scarecrow")
            assert "hide: scarecrow" in out and "1 marker" in out
            assert _flags(mem, base, 0) == 0x65 and _flags(mem, base, 1) == 0x67
            assert mg.status_payload(1, mem)["modes"]["hidden"] == ["scarecrow"]
            assert "unknown" in run_fill(tmp, mem, "hide=banana") and mg.MAP["hidden"] == {"scarecrow"}
            assert "all shown" in run_fill(tmp, mem, "hide=off")
            assert _flags(mem, base, 0) == 0x67 and mg.status_payload(1, mem)["modes"]["hidden"] == []
            mg.game_build = lambda pid: "1:00000001"     # a build whose offsets are not known
            assert "not verified" in run_fill(tmp, mem, "hide=scarecrow")
            assert _flags(mem, base, 0) == 0x67 and mg.MAP["hidden"] == set()
    finally:
        mg.game_build = real_build
        _map_reset()


def test_hide_accepts_a_raw_type_name_for_probing():
    assert mg.map_types("dig") == (0x3E,) and mg.map_types("t1b") == (0x1B,)
    assert mg.map_types("deathrun") == (0x4A, 0x48, 0x4B, 0x4C)
    assert mg.map_types("t1") == () and mg.map_types("tzz") == () and mg.map_types("0x1b") == ()
    mem, base = _map_world([(0x1B, 0x67), (0x09, 0x67)])
    _map_reset()
    try:
        mg.MAP["hidden"] = {"t1b"}
        assert mg.map_apply(mem) == 1
        assert _flags(mem, base, 0) == 0x65 and _flags(mem, base, 1) == 0x67
    finally:
        _map_reset()


def test_a_restarted_service_still_shows_what_the_old_one_hid():
    import tempfile
    mem, base = _map_world([(0x09, 0x67), (0x3E, 0x67)])
    _map_reset()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mg.MAP.update(file=tmp + "/map-held.json", pid=42, loaded=42)
            mg.MAP["hidden"] = {"scarecrow", "dig"}
            assert mg.map_apply(mem) == 2 and _flags(mem, base, 0) == 0x65
            mg.MAP.update(hidden=set(), held={}, loaded=None, pid=None)     # the service restarts
            mg.map_load(41)                                                  # another game process: ignored
            assert mg.MAP["held"] == {}
            mg.map_load(42)
            assert len(mg.MAP["held"]) == 2
            mg.map_apply(mem)                                                # hide=off
            assert _flags(mem, base, 0) == 0x67 and _flags(mem, base, 1) == 0x67
            assert mg.MAP["held"] == {}
    finally:
        _map_reset()


def test_owned_ammo_keeps_the_shotgun_and_weapons_with_shells():
    mg.AMMO_SEEN["names"].clear()
    ammo = {"shotgun": {"value": 0, "max": 7}, "rifle": {"value": 0, "max": 15},
            "thunder": {"value": 0, "max": 15}}
    assert list(mg.owned_ammo(ammo)) == ["shotgun"]                  # a new game: only the shotgun
    ammo["rifle"]["value"] = 3
    ammo["thunder"]["loaded"] = 1
    assert sorted(mg.owned_ammo(ammo)) == ["rifle", "shotgun", "thunder"]
    ammo["rifle"]["value"] = 0
    assert "rifle" in mg.owned_ammo(ammo)                       # spent, but it was owned
    mg.AMMO_SEEN["names"].clear()


def test_a_fill_and_the_auto_mode_skip_a_weapon_the_player_does_not_have():
    import tempfile
    mg.AMMO_SEEN["names"].clear()
    mem = FakeMemory(SparseMem())
    rifle = next(l for l in mg.LOCKS if l.name == "rifle")
    shotgun = next(l for l in mg.LOCKS if l.name == "shotgun")
    mem.put(0x23000, struct.pack("<IH", 0x33F90C70, 0))
    mem.put(0x24000, struct.pack("<IH", 0xA83A99C8, 0))
    rifle.objs, shotgun.objs = [0x23000], [0x24000]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "rifle shotgun")
        assert "shotgun: 0 -> 99" in out and "rifle" not in out, out   # skipped without a word
        with tempfile.TemporaryDirectory() as tmp2:
            alone = run_fill(tmp2, mem, "rifle")
        assert "rifle: you do not have this weapon yet" in alone, alone
        assert struct.unpack("<H", mem.read(0x23000 + 4, 2))[0] == 0
        mem.put(0x23000 + 4, struct.pack("<H", 3))           # the rifle is picked up
        mg.AMMO_SEEN["names"].clear()
        mem.put(0x23000 + 4, struct.pack("<H", 0))
        assert not mg.ammo_owned("rifle", 0)
        assert mg.ammo_owned("rifle", 2) and mg.ammo_owned("rifle", 0)   # seen once: owned
    finally:
        rifle.objs, shotgun.objs = [], []
        mg.AMMO_SEEN["names"].clear()


def test_status_looks_for_the_ammo_table_again_when_the_known_one_stopped_reading():
    mem = FakeMemory(SparseMem())
    real = (mg.find_ammo, mg.read_ammo, mg.update_ammo_objects, mg.game_build)
    calls = []
    answers = iter([{}, {"shotgun": {"value": 1, "max": 7}}])
    mg.read_ammo = lambda m, p: next(answers)
    mg.find_ammo = lambda p, m, box=None: calls.append("scan")
    mg.update_ammo_objects = lambda *a, **k: None
    mg.AMMO_NEXT[0] = 0.0
    rifle = next(l for l in mg.LOCKS if l.name == "rifle")
    rifle.objs = [0x23000]                              # a table address that no longer reads
    try:
        got = mg.status_payload(1, mem)["values"].get("ammo")
        assert calls == ["scan"] and got == {"shotgun": {"value": 1, "max": 7}}, (calls, got)
    finally:
        mg.find_ammo, mg.read_ammo, mg.update_ammo_objects, mg.game_build = real
        rifle.objs = []
        mg.AMMO_NEXT[0] = 0.0


HARP_VT, HARP_OFF = 0x14127F868, 0x1C4


def _harpoon_world(reload_time=5.3, at=0x80000100):
    """Fake heap with one harpoon data object (vtable, then the reload time in seconds)."""
    mem = FakeMemory(SparseMem())
    base = 0x80000000
    mem.put(base, bytes(0x4000))
    mem.put(at, struct.pack("<Q", HARP_VT))
    mem.put(at + HARP_OFF, struct.pack("<f", reload_time))
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x4000, "rw-p")]
    return mem, at


def _reload(mem, at):
    return struct.unpack("<f", mem.read(at + HARP_OFF, 4))[0]


def _harpoon_reset():
    mg.HARPOON.update(on=False, obj=None, orig=None, next=0.0, scan=None)


def test_harpoon_mode_zeroes_the_reload_time_and_off_gives_it_back():
    mem, at = _harpoon_world(5.3)
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        assert _reload(mem, at) == 0.0 and mg.HARPOON["orig"] == struct.unpack("<f", struct.pack("<f", 5.3))[0]
        mg.set_harpoon(False, mem)
        assert abs(_reload(mem, at) - 5.3) < 1e-6 and not mg.HARPOON["on"]
    finally:
        _harpoon_reset()


def test_harpoon_mode_zeroes_again_when_the_game_rewrites_the_time():
    mem, at = _harpoon_world(5.3)
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        mem.write(at + HARP_OFF, struct.pack("<f", 4.0))        # an upgrade changed the base time
        mg.HARPOON["next"] = 0.0
        mg.harpoon_step(1, mem)
        assert _reload(mem, at) == 0.0 and mg.HARPOON["orig"] == 4.0
        mg.set_harpoon(False, mem)
        assert _reload(mem, at) == 4.0
    finally:
        _harpoon_reset()


def test_harpoon_mode_follows_the_object_when_the_game_recreates_it():
    mem, at = _harpoon_world(5.3)
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        mem.put(at, bytes(8))                                    # the old object is gone
        new = 0x80001000
        mem.put(new, struct.pack("<Q", HARP_VT))
        mem.put(new + HARP_OFF, struct.pack("<f", 5.3))
        mg.HARPOON["next"] = 0.0
        mg.harpoon_step(1, mem)
        assert _reload(mem, new) == 0.0 and mg.HARPOON["obj"] == new
        mg.set_harpoon(False, mem)
        assert _reload(mem, at) == 0.0                           # the dead object is left alone
        assert abs(_reload(mem, new) - 5.3) < 1e-6
    finally:
        _harpoon_reset()


def test_harpoon_mode_gives_back_the_default_time_when_it_found_the_time_already_zero():
    mem, at = _harpoon_world(0.0)                  # zeroed by hand before the mode was turned on
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        assert _reload(mem, at) == 0.0 and abs(mg.HARPOON["orig"] - 5.3) < 1e-6
        mg.set_harpoon(False, mem)
        assert abs(_reload(mem, at) - 5.3) < 1e-6
    finally:
        _harpoon_reset()


def test_harpoon_scan_is_spread_over_many_steps_so_the_service_keeps_answering():
    mem, at = _harpoon_world(5.3, at=0x80003100)      # the object sits in the fourth chunk
    _harpoon_reset()
    real = (mg.HARPOON_CHUNK, mg.HARPOON_BUDGET)
    mg.HARPOON_CHUNK, mg.HARPOON_BUDGET = 0x1000, 0.0   # one chunk a step, no matter the time
    reads = []
    real_read = mem.read
    mem.read = lambda a, n: (reads.append(n), real_read(a, n))[1]
    try:
        mg.set_harpoon(True)
        found_at = None
        for step in range(1, 12):
            reads.clear()
            mg.harpoon_step(1, mem)
            assert sum(n for n in reads if n >= 0x1000) <= 0x1000, (step, reads)   # at most one chunk read
            if mg.HARPOON["obj"] is not None:
                found_at = step
                break
        assert found_at is not None and found_at >= 3, found_at      # not in the first step: it took a few
        assert _reload(mem, at) == 0.0                                  # and it still removes the wait
    finally:
        mg.HARPOON_CHUNK, mg.HARPOON_BUDGET = real
        _harpoon_reset()


def test_harpoon_scan_waits_before_looking_again_when_nothing_was_found():
    mem, at = _harpoon_world(5.3)
    mem.put(at, bytes(8))                              # there is no harpoon object at all
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        assert mg.HARPOON["obj"] is None and mg.HARPOON["next"] > time.time() + 5   # no scan every loop
        assert mg.HARPOON["scan"] is None
    finally:
        _harpoon_reset()


def test_stopping_the_service_gives_the_harpoon_time_back():
    mem, at = _harpoon_world(5.3)
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        assert _reload(mem, at) == 0.0
        mg.stop_modes(mem)                           # the service stops or restarts
        assert abs(_reload(mem, at) - 5.3) < 1e-6 and not mg.HARPOON["on"]
    finally:
        _harpoon_reset()


def test_harpoon_mode_ignores_an_object_with_an_absurd_time():
    mem, at = _harpoon_world(7e31)
    _harpoon_reset()
    try:
        mg.set_harpoon(True)
        mg.harpoon_step(1, mem)
        assert mg.HARPOON["obj"] is None and mg.HARPOON["orig"] is None
        assert struct.unpack("<f", mem.read(at + HARP_OFF, 4))[0] == struct.unpack("<f", struct.pack("<f", 7e31))[0]
    finally:
        _harpoon_reset()


def test_harpoon_command_turns_the_mode_on_and_off_and_shows_it_in_status():
    import tempfile
    mem, at = _harpoon_world(5.3)
    _harpoon_reset()
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            assert "harpoon: on" in run_fill(tmp, mem, "harpoon=on")
            assert mg.status_payload(1, mem)["modes"]["harpoon"] is True
            assert "harpoon: off" in run_fill(tmp, mem, "harpoon=off")
            assert mg.status_payload(1, mem)["modes"]["harpoon"] is False
            assert "use harpoon=on" in run_fill(tmp, mem, "harpoon=maybe")
            mg.game_build = lambda pid: "1:00000001"
            assert "not verified" in run_fill(tmp, mem, "harpoon=on") and not mg.HARPOON["on"]
    finally:
        mg.game_build = real_build
        _harpoon_reset()


def _griffa_world(tokens=67, rank=7):
    """A fake state object behind the global pointer: tokens at +0x128, Legend rank at +0x134."""
    mem = FakeMemory(SparseMem())
    state = 0x30000
    mem.put(mg.STATE_PTR, struct.pack("<Q", state))
    mem.put(state + mg.TOKENS_OFF, struct.pack("<I", tokens))
    mem.put(state + mg.RANK_OFF, struct.pack("<I", rank))
    return mem, state


def _griffa_vals(mem, state):
    return (struct.unpack("<I", mem.read(state + mg.TOKENS_OFF, 4))[0],
            struct.unpack("<I", mem.read(state + mg.RANK_OFF, 4))[0])


def test_tokens_add_remove_and_clear_within_0_and_999():
    import tempfile
    mem, state = _griffa_world(67, 7)
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            assert "tokens: 67 -> 100" in run_fill(tmp, mem, "tokens=33")
            assert _griffa_vals(mem, state) == (100, 7)
            assert "tokens: 100 -> 97" in run_fill(tmp, mem, "tokens=-3")
            assert "tokens: 97 -> 999" in run_fill(tmp, mem, "tokens=5000") and _griffa_vals(mem, state)[0] == 999
            assert "tokens: 999 -> 0" in run_fill(tmp, mem, "tokens=-5000")
            run_fill(tmp, mem, "tokens=40")
            assert "tokens: 40 -> 0" in run_fill(tmp, mem, "tokens=clear")
            assert "give" in run_fill(tmp, mem, "tokens=abc") and _griffa_vals(mem, state)[0] == 0
            assert "give" in run_fill(tmp, mem, "tokens")                  # a bare name needs a value
    finally:
        mg.game_build = real_build


def test_rank_sets_the_legend_rank_and_max_is_10():
    import tempfile
    mem, state = _griffa_world(67, 7)
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            assert "rank: 7 -> 10" in run_fill(tmp, mem, "rank=max")
            assert _griffa_vals(mem, state) == (67, 10)
            assert "rank: 10 -> 4" in run_fill(tmp, mem, "rank=4")
            assert "give" in run_fill(tmp, mem, "rank=11") and _griffa_vals(mem, state)[1] == 4
            assert "give" in run_fill(tmp, mem, "rank=-1") and "give" in run_fill(tmp, mem, "rank=x")
    finally:
        mg.game_build = real_build


def _widget(mem, at, value):
    """A UI text widget as the Griffa screen keeps it: 0x00640064, 0x04000000, a float, two zero words."""
    mem.put(at, struct.pack("<IIfII", 0x00640064, 0x04000000, value, 0, 0))


def _settle_world(counter, balances):
    mem, state = _griffa_world(counter, 10)
    base = 0x80100000
    mem.put(base, bytes(0x1000))
    for k, value in enumerate(balances):
        _widget(mem, base + 0x40 * k, value)
    mg.BACKEND = FakeBackend(FakeMemory(SparseMem()))
    mg.BACKEND.regions_list = [(base, base + 0x1000, "rw-p")]
    return mem, state


def test_tokens_settle_takes_the_balance_shown_on_the_trade_screen_off_the_counter():
    import tempfile
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        # the balance (36) is on screen in four widgets; other widgets hold unrelated numbers
        mem, state = _settle_world(37, [36.0, 36.0, 36.0, 36.0, 0.0, 0.0, 7.5, 120.0, float("nan"), 1.79e-43])
        with tempfile.TemporaryDirectory() as tmp:
            out = run_fill(tmp, mem, "tokens=settle")
        assert "balance 36" in out and "37 -> 1" in out, out
        assert _griffa_vals(mem, state)[0] == 1
    finally:
        mg.game_build = real_build


def test_tokens_settle_writes_nothing_when_the_balance_is_not_clear():
    import tempfile
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        cases = {
            "no widget at all": [],
            "one lone copy": [36.0, 0.0, 0.0],
            "a tie between two numbers": [36.0, 36.0, 12.0, 12.0],
            "only values above the counter": [50.0, 50.0, 50.0],
            "only zeros (nothing left to settle)": [0.0, 0.0, 0.0],
        }
        for label, balances in cases.items():
            mem, state = _settle_world(37, balances)
            with tempfile.TemporaryDirectory() as tmp:
                out = run_fill(tmp, mem, "tokens=settle")
            assert "balance not found" in out or "nothing to settle" in out, (label, out)
            assert _griffa_vals(mem, state)[0] == 37, label
        mem, state = _settle_world(37, [36.0] * 3)
        mg.game_build = lambda pid: "1:00000001"
        with tempfile.TemporaryDirectory() as tmp:
            assert "not verified" in run_fill(tmp, mem, "tokens=settle")
        assert _griffa_vals(mem, state)[0] == 37
    finally:
        mg.game_build = real_build


def test_griffa_commands_are_not_part_of_all_and_refuse_bad_state():
    import tempfile
    mem, state = _griffa_world(67, 7)
    real_build = mg.game_build
    mg.game_build = lambda pid: next(iter(mg.SUPPORTED_BUILDS))
    try:
        assert "tokens" in mg.EXTRA and "rank" in mg.EXTRA
        with tempfile.TemporaryDirectory() as tmp:
            run_fill(tmp, mem, "all")
            assert _griffa_vals(mem, state) == (67, 7)                      # "all" never touches them
            mem.put(state + mg.TOKENS_OFF, struct.pack("<I", 4_000_000_000))
            out = run_fill(tmp, mem, "tokens=1")
            assert "not believable" in out
            assert struct.unpack("<I", mem.read(state + mg.TOKENS_OFF, 4))[0] == 4_000_000_000
            mem.put(state + mg.TOKENS_OFF, struct.pack("<I", 67))
            mem.put(state + mg.RANK_OFF, struct.pack("<I", 99))
            assert "not believable" in run_fill(tmp, mem, "rank=max")
            mem.put(state + mg.RANK_OFF, struct.pack("<I", 7))
            mem.put(mg.STATE_PTR, struct.pack("<Q", 0))
            assert "not found" in run_fill(tmp, mem, "tokens=1")
            mem.put(mg.STATE_PTR, struct.pack("<Q", state))
            mg.game_build = lambda pid: "1:00000001"
            assert "not verified" in run_fill(tmp, mem, "tokens=5") and _griffa_vals(mem, state) == (67, 7)
            assert "not verified" in run_fill(tmp, mem, "rank=max") and _griffa_vals(mem, state) == (67, 7)
    finally:
        mg.game_build = real_build


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
