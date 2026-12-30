"""Spike: dump bytes of the game's code to disassemble with objdump (read only)."""
import subprocess, sys, tempfile
sys.path.insert(0, "/usr/local/lib/mm-guard")
import linux_backend
b = linux_backend.LinuxBackend(); pid = b.find_pid(); mem = b.attach(pid)
start, n = int(sys.argv[1], 16), int(sys.argv[2], 0)
code = mem.read(start, n)
with tempfile.NamedTemporaryFile(suffix=".bin") as f:
    f.write(code); f.flush()
    print(subprocess.run(["objdump", "-D", "-b", "binary", "-mi386:x86-64", "-Mintel", f"--adjust-vma={start:#x}", f.name],
                         capture_output=True, text=True).stdout.split("\n", 7)[7])
