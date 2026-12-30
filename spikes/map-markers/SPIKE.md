# Spike: toggling map markers by type (MAP tab)

Date: 2026-12-30. Code: `strings_probe.py`, `instances.py`, `dump_icons.py`, `table.py`, `xrefs.py`, `disas.py`, `registry.py`, `nearest.py` (all read only, no tests, throwaway).

## Question

Can the service show or hide map markers by category (scavenging, strongholds, camps and so on) by writing to the game's memory, so a MAP tab can offer one switch per category?

## Answer

Yes. Bit 1 of the byte at `icon+0xC9` is the visible flag. Clearing it hides the marker on the map and setting it shows the marker again, and the game does not undo the write. The category is not mapped to names yet.

## Evidence

- The game exposes script natives `MapIconSetVisible`, `MapIconSetDiscovered`, `MapIconGetStatus`, `MapIconSetIconTypeOverride`, `RevealIcons`, `CountUnrevealedIcons`, and the classes `CMapIcon` and `CGameMapIcon` (strings in the image, RTTI).
- RTTI vtables: `CMapIcon` at `0x1412857d8` (23 to 40 live objects, they come and go with the streaming), `CGameMapIcon` at `0x1412637a0` (about 1090 live objects).
- The native registration (`0x141e70f70`) pairs each name with its handler: `MapIconSetVisible` is `0x141eb2b60`, `MapIconGetStatus` is `0x141eb2760`.
- `MapIconSetVisible` does `and byte [icon+0xC9], 0xFD` then `or byte [icon+0xC9], visible*2`: the visible flag is bit 1 of `icon+0xC9`. The helper at `0x141dc9980` reads it back (`if byte [icon+0xC8] != 0 and arg == 0 then 1, else bit 1 of [icon+0xC9]`).
- The icons come from a global manager at `0x1417f7f20`: `[mgr]` is an array base and `[mgr+8]` a count (1084 here), with elements of `0xD0` bytes, the id at `+0x30` and a `CGameMapIcon` vtable at `+0`.

## Calibration experiment (done)

1. Snapshot of the 1084 elements (`snap.py`), then the player used a lookout tower and five new markers appeared (a death run, a fortified scarecrow, a sniper, an oil transfer camp, a strong scarecrow).
2. Second snapshot and diff (`diff.py`): byte `+0xC9` changed in exactly 7 elements and every one gained bit 1 (`65 to 67`, `75 to 77`, `fd to ff` and so on). Two other elements changed only in moving data (position), so they are not markers. The 7 sit in one region of the map. The other flag bits of the byte are not understood and are left untouched.
3. Hiding: clearing bit 1 of those 7 (`hide7.py`) made the five markers disappear from the map. Setting it back restored them, and a third snapshot matched the second one byte for byte, except for one moving object.
4. Persistence: hiding all 227 markers of type `0x3e` (`toggle.py`) still held after 3 seconds, so the game does not recompute the flag every frame.

## Type (category)

Byte `+0x60` of the 7 revealed markers is `04, 4a, 31, 48, 09, 09, 09`, and across all elements it has about 50 distinct values (`3e` 228 times, `49` 200 times, `09` 97 times). It is the best candidate for the icon type, but its names are unknown: three of the five new markers share `09`, and the type `0x3e` markers were not visible near the player, so that test showed nothing. First mapping, confirmed in the game: type `0x09` is the scarecrow camps (the fortified and the strong scarecrow disappeared when the three `0x09` markers were hidden, and the death run, the sniper and the oil transfer camp stayed). Third mapping: type `0x3e` is the dig sites (named by the user after the 61 visible ones were hidden and shown). Second mapping, confirmed: type `0x4a` is the death run (hiding that marker alone removed it; the type `0x04` marker was not the death run). A name table (type to category) has to be built by hiding one type at a time and asking what disappeared.

## Recommendation

Build the MAP tab. The mechanism is proven and reversible. What is left:

1. Map the types to names: hide each common type in turn, ask what disappeared, group them into a few categories (the player's own names).
2. Service: find the icon array through the manager pointer (`0x1417f7f20`) or by the `CGameMapIcon` vtable, write only where the vtable, `+0xC8 == 0` and the type match, and remember the original byte so "show" restores it. No tracing is needed, only plain reads and writes.
3. Window: a MAP tab with one switch per category, behind the same command channel as the other modes.

Risks: the manager address and the offsets are valid for the build `76814792:5628a448` only (the service already checks the build and shows "Not verified" otherwise). The array can be reallocated, so the pointer is read again on every use. A save load recreates the markers and may reset the flags, so a switch that was on has to be applied again.

Further mappings from the user (probe switches): `0x02` legend encounter, `0x04` sniper, `0x05` treasure encounter, `0x06` intel encounter, `0x07` dig encounter. `0x0a` story mission, `0x0c` wasteland mission and `0x0d` its objectives are deliberately not offered. `0x0b`, `0x0f`, `0x11` and `0x14` show nothing on the map.

More mappings from the user: `0x43` minefield, `0x48`, `0x4b` and `0x4c` death runs (with `0x4a`), `0x2f`, `0x30`, `0x31` and `0x3d` dismantled camp, `0x1a` lookout post. `0x2b` (the forts) and `0x19` (a locked story mission) are deliberately not offered.

Last mapping: `0x17` encounter. The other probed types (`0x15`, `0x16`, `0x18`, `0x1b`, `0x1e`, `0x25`, `0x29`, `0x35`, `0x36`, `0x37`, `0x39`, `0x3a`, `0x3b`, `0x40` to `0x42`, `0x46`, `0x49`) showed nothing on the map and were dropped. The service still accepts `hide=tNN` for a raw type.
