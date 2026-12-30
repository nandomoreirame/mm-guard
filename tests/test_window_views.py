"""Checks for the window view models. Run: python3 tests/test_window_views.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from mm_window import views


def by_key(tiles, key):
    return next(t for t in tiles if t["key"] == key)


def test_resource_tiles_report_values_and_bars():
    tiles = views.resource_tiles({"health": {"value": 889.0, "max": 1000.0}})
    health = by_key(tiles, "health")
    assert (health["value"], health["max"]) == (889, 1000.0)
    assert health["percent"] == 89 and health["bar"] == 89
    assert health["reading"] is True and health["low"] is False
    nitro = by_key(tiles, "nitro")
    assert nitro["reading"] is False and nitro["value"] is None


def test_water_and_fuel_read_but_ammo_never_does():
    tiles = views.resource_tiles({
        "water": {"value": 500.0, "max": 1000.0},
        "fuel": {"value": 11.0, "max": 44.0},
        "scrap": {"value": 51.0, "max": 999999.0},
    })
    water = by_key(tiles, "water")
    assert water["reading"] is True and water["percent"] == 50
    fuel = by_key(tiles, "fuel")
    assert fuel["reading"] is True and fuel["percent"] == 25
    ammo = by_key(tiles, "ammo")
    assert ammo["reading"] is False and ammo["value"] is None
    assert ammo["bar"] == 0


def test_vehicle_tiles_are_locked_in_a_new_game_until_a_car_reads():
    new_game = views.resource_tiles({"scrap": {"value": 3.0, "max": 999999.0}})
    assert [t["key"] for t in new_game if t["locked"]] == ["car", "fuel", "nitro"]
    assert not by_key(new_game, "health")["locked"]                    # unreadable, not locked
    boost0 = views.resource_tiles({"scrap": {"value": 3.0, "max": 999999.0},
                                   "nitro": {"value": 0.0, "max": 4.0}})
    assert by_key(boost0, "nitro")["locked"]                           # a 0 reading does not unlock it
    driving = views.resource_tiles({"scrap": {"value": 3.0, "max": 999999.0},
                                    "car": {"value": 80.0, "max": 100.0}})
    assert not any(t["locked"] for t in driving)
    assert not any(t["locked"] for t in views.resource_tiles({}))      # no world yet: no reading only
    part = views.resource_tiles({"scrap": {"value": 3.0, "max": 999999.0},
                                 "car": {"value": 80.0, "max": 100.0},
                                 "fuel": {"value": 20.0, "max": 44.0}})
    assert not by_key(part, "nitro")["locked"]                         # a car exists: just no reading


def test_ammo_row_adds_the_loaded_count_when_the_weapon_is_known():
    tiles = views.resource_tiles({"ammo": {
        "shotgun": {"value": 5, "max": 7, "loaded": 3, "cap": 3},
        "rifle": {"value": 11, "max": 15},
        "thunder": {"value": 0, "max": 15, "loaded": 0, "cap": 2}}})
    rows = dict(by_key(tiles, "ammo")["rows"])
    assert rows["Shotgun"] == "8/10"          # 3 in the weapon + 5 in the bag, of 3 + 7
    assert rows["Rifle"] == "11/15"           # never seen in hand: the bag alone
    assert rows["Thunderpoon"] == "0/17"


def test_ammo_tile_shows_three_counts_without_a_bar():
    tiles = views.resource_tiles({"ammo": {
        "rifle": {"value": 7.0, "max": 10.0},
        "shotgun": {"value": 4.0, "max": 10.0},
        "thunder": {"value": 0.0, "max": 3.0}}})
    ammo = by_key(tiles, "ammo")
    assert ammo["reading"] is True and ammo["plain"] is True
    assert ammo["rows"] == [("Shotgun", "4/10"), ("Rifle", "7/10"),
                            ("Thunderpoon", "0/3")]
    assert ammo["low"] is False
    part = views.resource_tiles({"ammo": {
        "rifle": {"value": 7.0, "max": 10.0}}})
    assert by_key(part, "ammo")["rows"] == [("Rifle", "7/10")]     # weapons not owned are not listed
    assert views.command_for("ammo") == "rifle shotgun thunder"
    assert views.command_for("ammo", {"shotgun": {}}) == "shotgun"          # only what is owned
    assert views.command_for("ammo", {"rifle": {}, "shotgun": {}}) == "shotgun rifle"


def test_percent_follows_the_max_the_service_reports():
    tiles = views.resource_tiles({"fuel": {"value": 48.5, "max": 48.5}})
    fuel = by_key(tiles, "fuel")
    assert fuel["percent"] == 100 and fuel["text"] == "100%"
    tiles = views.resource_tiles({"fuel": {"value": 24.25, "max": 48.5}})
    assert by_key(tiles, "fuel")["percent"] == 50


def test_nitro_percent_uses_the_charges_of_the_save():
    tiles = views.resource_tiles({"nitro": {"value": 3.0, "max": 3.0}})
    assert by_key(tiles, "nitro")["percent"] == 100
    tiles = views.resource_tiles({"nitro": {"value": 4.0, "max": 1.0}})
    nitro = by_key(tiles, "nitro")
    assert nitro["text"] == "100%" and nitro["bar"] == 100


def test_tiles_follow_the_requested_grid_order():
    keys = [t["key"] for t in views.resource_tiles({})]
    assert keys == ["health", "water", "ammo", "car", "fuel", "nitro"]


def test_scrap_steps_are_fixed_buttons_within_the_limit():
    assert views.SCRAP_STEPS == (500, 1000, 5000, 10000)
    assert [views.scrap_step_label(n) for n in views.SCRAP_STEPS] == [
        "+500", "+1K", "+5K", "+10K"]
    assert all(views.scrap_command(str(n)) == f"scrap={n}"
               for n in views.SCRAP_STEPS)
    assert views.scrap_command("1000000") is None


def test_formatting_and_low_values():
    tiles = views.resource_tiles({
        "health": {"value": 100.0, "max": 1000.0},
        "nitro": {"value": 3.0, "max": 4.0},
    })
    assert by_key(tiles, "nitro")["text"] == "75%"
    assert by_key(tiles, "health")["text"] == "10%"
    car = views.resource_tiles({"car": {"value": 73.4942, "max": 100.0}})
    assert by_key(car, "car")["text"] == "73%"
    health = by_key(tiles, "health")
    assert health["low"] is True and health["percent"] == 10
    assert by_key(tiles, "nitro")["low"] is False


def test_commands_for_tiles_and_fill_all():
    assert views.command_for("health") == "health"
    assert views.command_for("nitro") == "nitro"
    assert views.command_for("car") == "car"
    assert views.command_for("water") == "water"
    assert views.command_for("fuel") == "fuel"
    assert views.command_for("all") == "all"


def test_nitro_has_one_segment_per_charge_and_a_spent_charge_empties_one():
    def tile(value, top):
        return by_key(views.resource_tiles({"nitro": {"value": value, "max": top}}), "nitro")
    assert tile(2.0, 2.0)["segments"] == [1.0, 1.0] and tile(2.0, 2.0)["text"] == "100%"
    assert tile(1.0, 2.0)["segments"] == [1.0, 0.0] and tile(1.0, 2.0)["text"] == "50%"
    assert tile(2.5, 3.0)["segments"] == [1.0, 1.0, 0.5]
    assert len(tile(4.0, 4.0)["segments"]) == 4
    assert tile(0.0, 3.0)["segments"] == [0.0, 0.0, 0.0]
    assert "segments" not in by_key(views.resource_tiles({"health": {"value": 5.0, "max": 10.0}}), "health")
    assert "segments" not in by_key(views.resource_tiles({}), "nitro")


def test_hide_all_command_lists_every_type_or_turns_off():
    assert views.hide_all_command(["dig", "legend"], True) == "hide=dig,legend"
    assert views.hide_all_command(["dig"], False) == "hide=off"
    assert views.hide_all_command([], True) == "hide=off"


def test_hide_command_adds_and_removes_map_types():
    assert views.hide_command([], "scarecrow", True) == "hide=scarecrow"
    assert views.hide_command(["scarecrow"], "deathrun", True) == "hide=deathrun,scarecrow"
    assert views.hide_command(["deathrun", "scarecrow"], "scarecrow", False) == "hide=deathrun"
    assert views.hide_command(["scarecrow"], "scarecrow", False) == "hide=off"
    assert views.hide_active(["scarecrow"], "scarecrow") and not views.hide_active([], "deathrun")


def test_scrap_command_validates_range():
    assert views.scrap_command("5000") == "scrap=5000"
    for bad in ("", "0", "-3", "abc", "1000000"):
        assert views.scrap_command(bad) is None, bad


def test_auto_groups_expand_ammo_into_three_weapons():
    assert views.AUTO_GROUPS["ammo"] == ("rifle", "shotgun", "thunder")
    assert views.auto_command(["car"], "ammo", True) == \
        "auto=car,rifle,shotgun,thunder"
    assert views.auto_command(["car", "rifle", "shotgun", "thunder"],
                              "ammo", False) == "auto=car"
    assert views.auto_command(["rifle", "shotgun", "thunder"],
                              "ammo", False) == "auto=off"
    assert views.auto_command([], "fuel", True) == "auto=fuel"
    assert views.auto_active(["rifle", "shotgun", "thunder"], "ammo") is True
    assert views.auto_active(["rifle", "shotgun"], "ammo") is False
    assert views.auto_active(["fuel"], "fuel") is True


def test_auto_command_adds_removes_and_clears():
    assert views.auto_command(["car", "nitro"], "nitro", False) == "auto=car"
    assert views.auto_command(["car"], "car", False) == "auto=off"
    assert views.auto_command(["car", "nitro"], "water", True) == \
        "auto=car,nitro,water"


def test_mode_and_up_commands():
    assert views.mode_command("god", True) == "god=on"
    assert views.mode_command("jump", True) == "jump=on"
    assert views.mode_command("fury", False) == "fury=off"
    assert views.up_command("10") == "up=10"
    for bad in ("", "0", "101", "abc"):
        assert views.up_command(bad) is None, bad


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("VIEWS_OK")
