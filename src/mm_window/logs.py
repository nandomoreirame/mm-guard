"""Journal line parsing, newest-first filtering and a capped buffer."""

import re

INNER_TIME = re.compile(r"^(\d{2}:\d{2}:\d{2})\s+(.*)$", re.S)
ERROR_HINTS = ("falhou", "traceback", "error", "exception", "failed")
MAX_LINES = 500


def _kind(message):
    lowered = message.lower()
    if any(hint in lowered for hint in ERROR_HINTS):
        return "error"
    if message.startswith("mm-fill:"):
        return "command"
    return "info"


def parse_line(line):
    """Split a journal line into (time, message, kind).

    Newest-first lists use this tuple shape everywhere.
    """
    line = line.rstrip("\n")
    head, sep, rest = line.partition("]: ")
    if not sep:
        return "--:--:--", line, _kind(line)
    match = INNER_TIME.match(rest)
    if match:
        return match.group(1), match.group(2), _kind(match.group(2))
    iso = head.split("T", 1)[1][:8] if "T" in head else "--:--:--"
    return iso, rest, _kind(rest)


def filter_lines(entries, which):
    """Entries of one filter, keeping the newest-first order."""
    if which == "all":
        return list(entries)
    want = "command" if which == "commands" else "error"
    return [entry for entry in entries if entry[2] == want]


def copy_text(entries):
    """Visible lines as <time> <message>, one per line."""
    return "\n".join(f"{when} {message}" for when, message, _kind in entries)


class LogBuffer:
    """Newest-first entries capped at the 500 newest."""

    def __init__(self):
        self.lines = []

    def add(self, entry):
        """Prepend entry and drop anything past the cap."""
        self.lines.insert(0, entry)
        del self.lines[MAX_LINES:]
