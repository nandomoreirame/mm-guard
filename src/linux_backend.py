"""Linux memory backend: the only module allowed to touch /proc and ptrace.

Wraps the hardware-breakpoint capture (scan plus short traced windows) and
plain memory reads behind the MemoryBackend interface, so the service and
its tests never open /proc themselves.
"""
import ctypes
import os
import re
import signal
import subprocess
import time

BASE = 0x140000000
SPAN = 0x4000000
WALL = 0x40000000
REGS = ("r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi orig_rax rip "
        "cs eflags rsp ss fs_base gs_base ds es fs gs").split()
DR_OFF = 848                                   # offsetof(struct user, u_debugreg)
ATTACH, DETACH, CONT, GETREGS, SETREGS, POKEUSER = 16, 17, 7, 12, 13, 6

libc = ctypes.CDLL(None, use_errno=True)
libc.ptrace.restype = ctypes.c_long
libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]


def ptrace(req, tid, addr=0, data=0):
    ctypes.set_errno(0)
    r = libc.ptrace(req, tid, addr, data)
    if r == -1 and ctypes.get_errno():
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
    return r


def game_pid(name="MadMax.exe"):
    out = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True).stdout.split()
    return int(out[0]) if out else None


def scan(pid, pattern):
    """Addresses in MadMax.exe matching an AOB pattern like 'F3 0F ?? 41'."""
    rx = re.compile(b"".join(b"." if t == "??" else re.escape(bytes([int(t, 16)]))
                             for t in pattern.split()), re.S)
    hits = []
    with open(f"/proc/{pid}/maps") as maps, open(f"/proc/{pid}/mem", "rb", 0) as mem:
        for line in maps:
            rng, perms = line.split()[:2]
            lo, hi = (int(x, 16) for x in rng.split("-"))
            if "r" not in perms or hi <= BASE or lo >= BASE + SPAN:
                continue
            mem.seek(lo)
            try:
                data = mem.read(hi - lo)
            except OSError:
                continue
            hits += [lo + m.start() for m in rx.finditer(data)]
    return hits


def _getregs(tid):
    buf = (ctypes.c_ulonglong * len(REGS))()
    ptrace(GETREGS, tid, 0, ctypes.addressof(buf))
    return buf


def _stop_thread(pid, tid):
    libc.syscall(234, pid, tid, signal.SIGSTOP)      # tgkill
    for _ in range(50):
        _, st = os.waitpid(tid, WALL)
        if not os.WIFSTOPPED(st):
            return False
        sig = os.WSTOPSIG(st)
        if sig == signal.SIGSTOP:
            return True
        ptrace(CONT, tid, 0, 0 if sig == signal.SIGTRAP else sig)
    return False


def capture_multi(pid, specs, secs=1.5, only_tids=None):
    """Watch up to 4 instructions in one short window.

    specs: list of (address, pred or None, max_hits). Returns one
    {register tuple: count} dict per spec, plus the set of threads that hit each.
    only_tids limits the threads traced (default: all). Stops when every spec has
    its hits or after secs. Always detaches and clears DR7.
    """
    specs = specs[:4]
    results = [dict() for _ in specs]
    hit_tids = [set() for _ in specs]
    counts = [0] * len(specs)
    addr_idx = {sp[0]: i for i, sp in enumerate(specs)}
    dr7 = sum(1 << (2 * i) for i in range(len(specs)))
    rip_i, fl_i = REGS.index("rip"), REGS.index("eflags")
    tids = []
    try:
        all_t = sorted(int(x) for x in os.listdir(f"/proc/{pid}/task"))
        for t in ([x for x in all_t if x in only_tids] if only_tids else all_t):
            try:
                ptrace(ATTACH, t)
                _, st = os.waitpid(t, WALL)
                if not os.WIFSTOPPED(st):
                    continue
                tids.append(t)                          # listed first so cleanup always runs
                for i, sp in enumerate(specs):
                    ptrace(POKEUSER, t, DR_OFF + i * 8, sp[0])
                ptrace(POKEUSER, t, DR_OFF + 7 * 8, dr7)
            except OSError:
                pass
        for t in tids:
            ptrace(CONT, t, 0, 0)
        end = time.time() + secs
        while time.time() < end and tids and any(c < sp[2] for c, sp in zip(counts, specs)):
            try:
                t, st = os.waitpid(-1, WALL | os.WNOHANG)
            except ChildProcessError:
                break
            if t == 0:
                time.sleep(0.0005)
                continue
            if not os.WIFSTOPPED(st):
                if t in tids:
                    tids.remove(t)
                continue
            sig = os.WSTOPSIG(st)
            if sig != signal.SIGTRAP:
                ptrace(CONT, t, 0, sig)
                continue
            r = _getregs(t)
            i = addr_idx.get(r[rip_i])
            if i is not None:
                if counts[i] < specs[i][2]:
                    pred = specs[i][1]
                    if pred is None or pred(dict(zip(REGS, r))):
                        counts[i] += 1
                        key = tuple(r)
                        results[i][key] = results[i].get(key, 0) + 1
                        hit_tids[i].add(t)
                r[fl_i] |= 0x10000                      # RF: step over the breakpoint once
                ptrace(SETREGS, t, 0, ctypes.addressof(r))
            ptrace(CONT, t, 0, 0)
    finally:
        for t in tids:
            try:
                if _stop_thread(pid, t):
                    ptrace(POKEUSER, t, DR_OFF + 7 * 8, 0)
                    ptrace(DETACH, t, 0, 0)
            except OSError:
                pass
    return results, hit_tids


def capture(pid, target, cond=None, secs=8.0, max_hits=2000, pred=None):
    """One instruction. cond is (register name, value) or None; pred filters further."""
    def both(r):
        return (cond is None or r[cond[0]] == cond[1]) and (pred is None or pred(r))
    return capture_multi(pid, [(target, both, max_hits)], secs)[0][0]


def regs_dict(key):
    return dict(zip(REGS, key))


class LinuxMemory:
    """Checked handle on one process memory image via /proc/<pid>/mem."""

    def __init__(self, handle):
        self._handle = handle

    def read(self, addr, n):
        """Return exactly n bytes at addr or raise OSError."""
        try:
            self._handle.seek(addr)
            data = self._handle.read(n)
        except (ValueError, OverflowError) as e:
            raise OSError(str(e))
        if len(data) != n:
            raise OSError("short read")
        return data

    def write(self, addr, data):
        """Write data at addr or raise OSError."""
        try:
            self._handle.seek(addr)
            self._handle.write(data)
        except (ValueError, OverflowError) as e:
            raise OSError(str(e))

    def close(self):
        """Release the underlying handle."""
        self._handle.close()


class LinuxBackend:
    """MemoryBackend over /proc and ptrace for one configured process image."""

    def __init__(self, name="MadMax.exe", base=0x140000000, span=0x4000000):
        self._name = name
        self._base = base
        self._span = span

    def find_pid(self):
        """Return the game process id or None when it is not running."""
        out = subprocess.run(
            ["pgrep", "-x", self._name], capture_output=True, text=True
        ).stdout.split()
        return int(out[0]) if out else None

    def attach(self, pid):
        """Open the memory of pid for checked reads and writes."""
        return LinuxMemory(open(f"/proc/{pid}/mem", "r+b", 0))

    def game_build(self, pid):
        """Return "size:stamp" of the mapped game exe (PE timestamp) or None."""
        path = None
        try:
            with open(f"/proc/{pid}/maps") as maps:
                for line in maps:
                    parts = line.split(None, 5)
                    if len(parts) == 6 and parts[5].strip().endswith("/" + self._name):
                        path = parts[5].strip()
                        break
            if path is None:
                return None
            with open(path, "rb") as exe:
                head = exe.read(0x400)
                size = os.fstat(exe.fileno()).st_size
        except OSError:
            return None
        if head[:2] != b"MZ" or len(head) < 0x40:
            return None
        pe = int.from_bytes(head[0x3C:0x40], "little")
        if pe + 12 > len(head) or head[pe:pe + 4] != b"PE\0\0":
            return None
        stamp = int.from_bytes(head[pe + 8:pe + 12], "little")
        return f"{size}:{stamp:08x}"

    def regions(self, pid):
        """Return every mapped region of pid as (lo, hi, perms) tuples."""
        found = []
        with open(f"/proc/{pid}/maps") as maps:
            for line in maps:
                rng, perms = line.split()[:2]
                lo, hi = (int(x, 16) for x in rng.split("-"))
                found.append((lo, hi, perms))
        return found

    def scan(self, pid, pattern):
        """Return addresses in the image matching an AOB pattern string."""
        rx = re.compile(b"".join(b"." if t == "??" else re.escape(bytes([int(t, 16)]))
                                 for t in pattern.split()), re.S)
        hits = []
        with open(f"/proc/{pid}/maps") as maps, open(f"/proc/{pid}/mem", "rb", 0) as mem:
            for line in maps:
                rng, perms = line.split()[:2]
                lo, hi = (int(x, 16) for x in rng.split("-"))
                if "r" not in perms or hi <= self._base or lo >= self._base + self._span:
                    continue
                try:
                    mem.seek(lo)
                    data = mem.read(hi - lo)
                except OSError:
                    continue
                hits += [lo + m.start() for m in rx.finditer(data)]
        return hits

    def capture_breakpoints(self, pid, specs, secs=1.5, only_tids=None):
        """Capture register states per spec and the hitting thread ids."""
        results, hit_tids = capture_multi(pid, specs, secs, only_tids)
        return [[regs_dict(key) for key in seen] for seen in results], hit_tids
