"""Spike H4: does a file capability work on a PyInstaller binary?"""
import ctypes
import ctypes.util
import os
import subprocess
import sys

PTRACE_ATTACH = 16
PTRACE_DETACH = 17


def main() -> int:
    pid = int(sys.argv[1])
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
    libc.ptrace.restype = ctypes.c_long
    if libc.ptrace(PTRACE_ATTACH, pid, None, None) == -1:
        print("PTRACE_FAIL", os.strerror(ctypes.get_errno()))
    else:
        os.waitpid(pid, 0x40000000)  # __WALL
        libc.ptrace(PTRACE_DETACH, pid, None, None)
        print("PTRACE_OK")
    r = subprocess.run(["pgrep", "-x", "systemd"], capture_output=True)
    print("PGREP_OK" if r.returncode == 0 else "PGREP_FAIL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
