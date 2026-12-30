"""Hardware-breakpoint capture for Mad Max (Proton). Read-only on the game.

An AOB scan of MadMax.exe finds an instruction. DR0 is set to its address in
every thread, and each hit gives the registers at that instruction, which is
how the Cheat Engine hook scripts find their objects, without patching code.
Needs CAP_SYS_PTRACE.
"""
import ctypes, os, re, signal, subprocess, time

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

def game_pid():
    out = subprocess.run(["pgrep", "-x", "MadMax.exe"], capture_output=True, text=True).stdout.split()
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
