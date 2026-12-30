"""Checks for the window log parsing. Run: python3 tests/test_window_logs.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import logs

COMMAND = ("2026-12-29T14:39:16-03:00 cachyos-dellx8664 python3[2131434]: "
           "14:39:16 mm-fill: water: already full (1000)")
INFO = ("2026-12-29T14:39:34-03:00 cachyos-dellx8664 python3[2131434]: "
        "14:39:34 nitro: 1.042 -> 4.0")
STARTED = ("2026-12-29T14:41:08-03:00 cachyos-dellx8664 systemd[8924]: "
           "Started Mad Max: nitro (...)")
TRACE = ("2026-12-29T14:39:16-03:00 cachyos-dellx8664 python3[2131434]: "
         "14:39:16 Traceback (most recent call last)")


def test_parse_command_info_and_started_lines():
    time, message, kind = logs.parse_line(COMMAND)
    assert time == "14:39:16"
    assert message == "mm-fill: water: already full (1000)"
    assert kind == "command"
    time, message, kind = logs.parse_line(INFO)
    assert time == "14:39:34" and kind == "info"
    time, message, kind = logs.parse_line(STARTED)
    assert time == "14:41:08" and kind == "info"


def test_parse_error_lines_and_plain_text():
    for text in (TRACE,
                 "2026-12-29T14:39:16-03:00 h python3[1]: 14:39:16Broken falhou",
                 "2026-12-29T14:39:16-03:00 h python3[1]: 14:39:16 failed to write",
                 "2026-12-29T14:39:16-03:00 h python3[1]: 14:39:16 mm-fill: Error direto"):
        assert logs.parse_line(text)[2] == "error", text
    time, message, kind = logs.parse_line("-- No entries --")
    assert (time, message, kind) == ("--:--:--", "-- No entries --", "info")


def test_filter_keeps_newest_first_and_buffer_caps_at_500():
    entries = [logs.parse_line(line) for line in
               (COMMAND, INFO, STARTED, TRACE)]
    assert logs.filter_lines(entries, "commands") == [entries[0]]
    assert logs.filter_lines(entries, "errors") == [entries[3]]
    assert logs.filter_lines(entries, "all") == entries
    buf = logs.LogBuffer()
    for i in range(520):
        buf.add((f"00:00:{i % 60:02d}", f"line {i}", "info"))
    assert len(buf.lines) == 500
    assert buf.lines[0][1] == "line 519"
    assert logs.copy_text(buf.lines[:2]) == (
        "00:00:39 line 519\n00:00:38 line 518")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("LOGS_OK")
