"""The commands the panel may send to the mm-guard service.

The list is closed and mirrors `mm-fill --help`. A token that is not on it never reaches
the service, so the web page cannot ask for anything the author did not allow.
"""

import re

MAX_TOKENS = 12
SCRAP_MAX = 999_999
FILL = frozenset({"all", "health", "water", "car", "fuel", "nitro", "rifle", "shotgun",
                  "thunder", "fury", "scrap"})
MODES = frozenset({"god", "jump", "fury", "harpoon"})
AUTO_NAMES = frozenset({"water", "nitro", "rifle", "shotgun", "thunder", "health", "fuel",
                        "car", "heal"})
HIDE_CATEGORIES = ("scarecrow", "deathrun", "dig", "legend", "sniper", "treasure", "intel",
                   "digencounter", "minefield", "campcleared", "encounter")
_SAFE = re.compile(r"[a-z0-9=,]+")


def _names(value, allowed):
    parts = value.split(",")
    return all(p in allowed for p in parts)


def _token(tok):
    if not isinstance(tok, str) or not _SAFE.fullmatch(tok):
        raise ValueError("bad token")
    name, sep, value = tok.partition("=")
    if not sep:
        if name in FILL:
            return tok
        raise ValueError(f"unknown command: {name}")
    if name == "scrap":
        if value.isdigit() and 1 <= int(value) <= SCRAP_MAX:
            return f"scrap={int(value)}"
        raise ValueError("scrap needs a whole number from 1 to 999999")
    if name in MODES:
        if value in ("on", "off"):
            return tok
        raise ValueError(f"{name} takes on or off")
    if name == "auto":
        if value == "off" or _names(value, AUTO_NAMES):
            return tok
        raise ValueError("auto needs known names or off")
    if name == "hide":
        if value == "off" or _names(value, HIDE_CATEGORIES):
            return tok
        raise ValueError("hide needs map categories or off")
    raise ValueError(f"unknown command: {name}")


def validate(tokens):
    """Return the tokens when every one is allowed, else raise ValueError."""
    if not isinstance(tokens, list) or not 1 <= len(tokens) <= MAX_TOKENS:
        raise ValueError(f"send 1 to {MAX_TOKENS} tokens")
    return [_token(t) for t in tokens]


def to_text(tokens):
    """The line the service reads from its request file."""
    return " ".join(tokens)
