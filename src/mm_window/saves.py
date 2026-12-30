"""Which save the game is running: slot and the time it was saved, read from the file header.

The save format was worked out by the Mad Max save editor project (docs/FORMAT.md in
github.com/Rick-Thompson/MadMax_Savegame_Editor_Project): every byte is XOR'd with a fixed
32-byte key and the header holds a magic number, the slot and the local save time.
This module only reads those few header fields and never writes a save.
"""

import datetime
import glob
import os
import re
import struct

KEY = bytes.fromhex("ead5bad5eed5abeeba57abaaabbaabee" "ba75aa57aed5abeaba75ae75abab5dd5")
MAGIC = 0x33116F7F
HEADER = 0x60                       # bytes that hold every field read here
NAME = re.compile(r"GameSave(\d\d)\.sav$")


def save_dirs(env=None):
    """Folders the game loads its saves from (the Steam userdata remote folder)."""
    env = os.environ if env is None else env
    if env.get("MM_WINDOW_SAVES"):
        return [env["MM_WINDOW_SAVES"]]
    home = os.path.expanduser("~")
    return sorted(set(
        glob.glob(os.path.join(home, ".local/share/Steam/userdata/*/234140/remote"))
        + glob.glob(os.path.join(home, ".steam/*/userdata/*/234140/remote"))))


def read_header(path):
    """{slot, saved} for a save file, or None when it is not a Mad Max save."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(HEADER)
    except OSError:
        return None
    if len(raw) < HEADER:
        return None
    plain = bytes(b ^ KEY[i % len(KEY)] for i, b in enumerate(raw))
    if struct.unpack_from("<I", plain, 0x04)[0] != MAGIC:
        return None
    slot = plain[0x48]
    year, month, day, hour, minute = struct.unpack_from("<HBBBB", plain, 0x4C)
    try:
        saved = datetime.datetime(year, month, day, hour, minute)
    except ValueError:
        return None
    return {"slot": slot, "saved": saved}


def current_save(dirs):
    """The save written last: the game saves into the slot it runs, so that one is current."""
    best = None
    for folder in dirs:
        for path in glob.glob(os.path.join(folder, "GameSave??.sav")):
            if not NAME.search(path):
                continue
            try:
                mtime = os.path.getmtime(path)
            except OSError:
                continue
            if best is None or mtime > best[0]:
                best = (mtime, path)
    if best is None:
        return None
    info = read_header(best[1])
    if info is None:
        return None
    info["path"], info["mtime"] = best[1], best[0]
    return info
