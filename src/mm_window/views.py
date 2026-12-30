"""Pure view models for the Resources and Modes tabs (no GTK here)."""

from mm_window import i18n

COMMANDS = {"health": "health", "nitro": "nitro", "car": "car",
            "water": "water", "fuel": "fuel", "ammo": "rifle shotgun thunder", "all": "all"}
TILE_ORDER = ("health", "water", "ammo", "car", "fuel", "nitro")
READABLE = {"health": 1000.0, "nitro": 4.0, "car": 100.0,
            "water": 1000.0, "fuel": 44.0}
SCRAP_MAX = 999999.0
SCRAP_STEPS = (500, 1000, 5000, 10000)
AMMO_ORDER = ("shotgun", "rifle", "thunder")


def _percent(value, maximum):
    return int(round(100 * value / maximum))


def _ammo_tile(found):
    """The ammo tile: one count row per weapon the service reports (shells held / most it
    holds), no bar. A weapon the player does not own yet is not listed."""
    found = found or {}
    rows = []
    for weapon in AMMO_ORDER:
        item = found.get(weapon)
        if item is None:
            continue
        # the weapon in hand holds shells outside the bag: add them when the service saw them
        have = item["value"] + item.get("loaded", 0)
        top = item["max"] + item.get("cap", 0)
        rows.append((i18n.tr("ammo_" + weapon), f"{have:.0f}/{top:.0f}"))
    return {"key": "ammo", "reading": bool(found), "plain": True,
            "value": None, "max": None, "percent": 0, "bar": 0,
            "text": "", "rows": rows, "low": False}


def nitro_segments(value, top):
    """One fill fraction (0 to 1) per whole nitro charge, left to right.

    Two charges give two segments; a spent charge empties its segment.
    """
    count = max(1, min(8, int(top + 1e-6)))
    return [max(0.0, min(1.0, value - i)) for i in range(count)]


VEHICLE_TILES = ("car", "fuel", "nitro")


def vehicles_locked(values):
    """True in a new game: the world reads (health, water, scrap or ammo) but there is no car yet.

    The car, its fuel and its boost only exist once the game hands the player a vehicle.
    """
    world = any(key in values for key in ("health", "water", "scrap", "ammo"))
    return world and "car" not in values


def resource_tiles(values):
    """One tile dict per resource in grid order.

    Tiles without a reading (and ammo, which never reads)
    carry reading False and no number. The car, fuel and boost tiles are locked while the
    player has no vehicle yet, even when the boost reads 0.
    """
    locked = vehicles_locked(values)
    tiles = _resource_tiles(values)
    for tile in tiles:
        tile["locked"] = locked and tile["key"] in VEHICLE_TILES
    return tiles


def _resource_tiles(values):
    tiles = []
    for key in TILE_ORDER:
        if key == "ammo":
            tiles.append(_ammo_tile(values.get("ammo")))
            continue
        maximum = READABLE.get(key)
        found = values.get(key) if maximum is not None else None
        if found is None:
            tiles.append({"key": key, "reading": False, "value": None,
                          "max": maximum, "percent": 0, "bar": 0,
                          "text": "", "low": False})
            continue
        value = found["value"]
        top = found["max"] or maximum
        text = f"{min(_percent(value, top), 100)}%"
        tile = {"key": key, "reading": True, "value": value,
                "max": found["max"], "percent": _percent(value, top),
                "bar": min(_percent(value, top), 100), "text": text,
                "low": value < top / 4}
        if key == "nitro":
            tile["segments"] = nitro_segments(value, top)
        tiles.append(tile)
    return tiles


def command_for(tile, ammo=None):
    """Channel command for a tile; the ammo tile fills only the weapons the service reports."""
    if tile == "ammo" and ammo:
        return " ".join(w for w in AMMO_ORDER if w in ammo)
    return COMMANDS[tile]


def scrap_step_label(amount):
    """Short button label for a fixed scrap amount, e.g. +5K."""
    return f"+{amount}" if amount < 1000 else f"+{amount // 1000}K"


def scrap_command(text):
    """scrap=N for a valid amount, else None."""
    try:
        amount = int(str(text).strip())
    except (ValueError, AttributeError):
        return None
    if not 1 <= amount <= SCRAP_MAX:
        return None
    return f"scrap={amount}"


AUTO_GROUPS = {"ammo": ("rifle", "shotgun", "thunder")}


def _auto_names(key):
    return AUTO_GROUPS.get(key, (key,))


def auto_active(current, key):
    """True when every service name behind this switch is automatic."""
    return all(name in current for name in _auto_names(key))


def auto_command(current, key, on):
    """auto= command toggling a switch (a group is several names).

    Removing the last name turns automatic mode off.
    """
    names = _auto_names(key)
    if on:
        return "auto=" + ",".join(sorted(set(current) | set(names)))
    kept = [item for item in current if item not in names]
    return "auto=off" if not kept else "auto=" + ",".join(kept)


HIDE_KEYS = ("scarecrow", "deathrun", "dig", "legend", "sniper", "treasure", "intel",
             "digencounter", "minefield", "campcleared", "lookout", "encounter")


def hide_active(current, key):
    """True when the service hides this marker type on the map."""
    return key in current


def hide_command(current, key, on):
    """hide= command toggling one marker type; no type left means hide=off."""
    names = set(current) | {key} if on else set(current) - {key}
    return "hide=" + (",".join(sorted(names)) if names else "off")


def hide_all_command(keys, on):
    """hide= command hiding every given marker type, or hide=off. Main missions are never in keys."""
    return "hide=" + (",".join(sorted(keys)) if on and keys else "off")


def mode_command(mode, on):
    """mode=on|off for a simple switch."""
    return f"{mode}={'on' if on else 'off'}"


UP_MAX = 100.0


def up_command(text):
    """up=N for a valid height in metres, else None."""
    try:
        amount = float(str(text).strip().replace(",", "."))
    except (ValueError, AttributeError):
        return None
    if not 0 < amount <= UP_MAX:
        return None
    return f"up={amount:g}"
