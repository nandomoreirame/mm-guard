"""Reading the slot and save time of the save the game runs, from a synthetic header."""
import os
import struct
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mm_window import saves


def write_save(folder, name, slot, when, mtime=None, magic=saves.MAGIC):
    plain = bytearray(0x100)
    struct.pack_into("<I", plain, 0x04, magic)
    plain[0x48] = slot
    struct.pack_into("<HBBBB", plain, 0x4C, *when)
    path = os.path.join(folder, name)
    with open(path, "wb") as fh:
        fh.write(bytes(b ^ saves.KEY[i % len(saves.KEY)] for i, b in enumerate(plain)))
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def test_header_gives_the_slot_and_the_local_save_time():
    with tempfile.TemporaryDirectory() as tmp:
        path = write_save(tmp, "GameSave02.sav", 2, (2026, 12, 30, 1, 19))
        got = saves.read_header(path)
        assert got["slot"] == 2 and got["saved"].isoformat() == "2026-12-30T01:19:00"


def test_a_file_that_is_not_a_save_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        bad = write_save(tmp, "GameSave01.sav", 1, (2026, 1, 1, 0, 0), magic=1234)
        assert saves.read_header(bad) is None
        short = os.path.join(tmp, "GameSave05.sav")
        open(short, "wb").write(b"abc")
        assert saves.read_header(short) is None
        assert saves.read_header(os.path.join(tmp, "missing.sav")) is None
        impossible = write_save(tmp, "GameSave06.sav", 6, (2026, 13, 45, 25, 61))
        assert saves.read_header(impossible) is None


def test_the_current_save_is_the_one_written_last():
    with tempfile.TemporaryDirectory() as tmp:
        now = time.time()
        write_save(tmp, "GameSave01.sav", 1, (2026, 12, 30, 1, 24), mtime=now)
        write_save(tmp, "GameSave02.sav", 2, (2026, 12, 30, 1, 19), mtime=now - 300)
        write_save(tmp, "Settings.sav", 9, (2026, 1, 1, 0, 0), mtime=now + 50)   # not a slot file
        got = saves.current_save([tmp])
        assert got["slot"] == 1 and got["saved"].minute == 24
        assert saves.current_save([os.path.join(tmp, "nope")]) is None


def test_save_dirs_can_be_overridden_for_tests():
    assert saves.save_dirs({"MM_WINDOW_SAVES": "/x"}) == ["/x"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("SAVES_OK")
