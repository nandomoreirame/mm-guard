"""Checks for mm_web. Run: python3 tests/test_web_commands.py"""

from web_support import raises, run_all
from mm_web import commands


def test_fill_names_and_all_pass_through():
    assert commands.validate(["water", "health"]) == ["water", "health"]
    assert commands.validate(["all"]) == ["all"]
    assert commands.validate(["fury"]) == ["fury"]


def test_scrap_takes_a_whole_number_in_range():
    assert commands.validate(["scrap=5000"]) == ["scrap=5000"]
    assert commands.validate(["scrap"]) == ["scrap"]
    for bad in ("scrap=0", "scrap=-5", "scrap=1000000", "scrap=abc", "scrap=1.5", "scrap="):
        with raises(ValueError):
            commands.validate([bad])


def test_modes_take_on_or_off():
    assert commands.validate(["god=on", "jump=off", "fury=on", "harpoon=off"]) == [
        "god=on", "jump=off", "fury=on", "harpoon=off"]
    for bad in ("god=maybe", "jump=1", "harpoon=", "god=ON"):
        with raises(ValueError):
            commands.validate([bad])


def test_auto_takes_known_names_or_off():
    assert commands.validate(["auto=nitro,car"]) == ["auto=nitro,car"]
    assert commands.validate(["auto=off"]) == ["auto=off"]
    for bad in ("auto=bogus", "auto=nitro,bogus", "auto=", "auto=nitro,,car"):
        with raises(ValueError):
            commands.validate([bad])


def test_hide_takes_map_categories_or_off():
    assert commands.validate(["hide=scarecrow,sniper"]) == ["hide=scarecrow,sniper"]
    assert commands.validate(["hide=off"]) == ["hide=off"]
    assert len(commands.HIDE_CATEGORIES) == 11
    for bad in ("hide=nothing", "hide=t1b", "hide=", "hide=scarecrow,"):
        with raises(ValueError):
            commands.validate([bad])


def test_anything_else_is_refused():
    for bad in (["rm"], ["status"], ["up=10"], ["pos"], ["water;health"], ["water health"],
                ["water\nhealth"], [""], [" water"], ["WATER"], [1], [None], "water", {"a": 1}):
        with raises(ValueError):
            commands.validate(bad)


def test_empty_and_long_requests_are_refused():
    with raises(ValueError):
        commands.validate([])
    with raises(ValueError):
        commands.validate(["water"] * (commands.MAX_TOKENS + 1))
    assert commands.validate(["water"] * commands.MAX_TOKENS)


def test_text_joins_the_tokens_with_spaces():
    assert commands.to_text(["water", "scrap=500"]) == "water scrap=500"


if __name__ == "__main__":
    run_all(globals(), "WEB_COMMANDS_OK")
