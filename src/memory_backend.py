"""Memory access behind an interface; the service only uses these types."""
from typing import Protocol


class Memory(Protocol):
    """Open handle on one process memory image with checked reads and writes."""

    def read(self, addr: int, n: int) -> bytes:
        """Return exactly n bytes at addr or raise OSError."""
        ...

    def write(self, addr: int, data: bytes) -> None:
        """Write data at addr or raise OSError."""
        ...

    def close(self) -> None:
        """Release the underlying handle."""
        ...


class MemoryBackend(Protocol):
    """Process lookup plus the memory operations the service needs."""

    def find_pid(self) -> int | None:
        """Return the game process id or None when it is not running."""
        ...

    def attach(self, pid: int) -> Memory:
        """Open the memory of pid for checked reads and writes."""
        ...

    def game_build(self, pid: int) -> str | None:
        """Return a build id (size:timestamp) of the game executable or None."""
        ...

    def regions(self, pid: int) -> list:
        """Return every mapped region of pid as (lo, hi, perms) tuples."""
        ...

    def scan(self, pid: int, pattern: str) -> list:
        """Return addresses in the image matching an AOB pattern string."""
        ...

    def capture_breakpoints(
        self, pid: int, specs: list, secs: float = 1.5, only_tids=None
    ) -> tuple:
        """Capture register states per spec and the hitting thread ids."""
        ...
