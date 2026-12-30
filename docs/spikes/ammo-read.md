# Spike: ammo reading (H2)

Date: 2026-12-29. Probe: `spikes/ammo/ammo_probe.py` (read-only, INV2). Dumps: `spikes/ammo/dump-before.json`, `dump-after.json`.

## Method

- AOB `C3 0F B7 40 04 C3` (skip 1): 1 match at `0x141fffb85`.
- Step A: one thread hit it in 0.6 s (the main thread, `tid == pid`).
- Step B: traced only that thread (5 s max), took `rax` of the first hit (`0x80783990`, the same in both runs), read 0x100 bytes on each side at an 8-byte stride.
- Between the dumps the player fired 3 rifle shots and 1 shotgun shot (the plan asked for 2 rifle shots; 3 is stricter).
- The `mm-guard` unit was stopped during both runs, so nothing else wrote to the table. No thread stayed in state `T` afterwards.

## Result

| weapon | id | count before | count after | maximum candidate | verdict |
|---|---|---|---|---|---|
| rifle | `0x33F90C70` | 0 | 0 | none (`+6` = 1, a flag) | not tracking |
| shotgun | `0xA83A99C8` | 4 | 4 | none (`+6` = 1) | unchanged (infinite-ammo mod may mask it) |
| thunderpoon | `0xDE7296A9` | 3 | 3 | none (`+6` = 1) | unchanged (no shot fired) |

Of 64 entries in the window, 1 changed between the dumps (offset -64, a pointer-like value outside the weapon entries). No `u16` within 16 bytes of an entry is a plausible maximum: `+6` is 1 for every weapon.

Verdict: NOT READABLE

The rifle count stayed 0 after 3 shots. This entry is not the live magazine or reserve count the HUD shows. It is a table the code at the AOB reads, but not the per-shot counter. The live counter lives somewhere else (probably in the weapon object, not in this id table).

## Decision

- RISK-002 plan B applies: the Resources tab shows "No reading" for ammo. The reload button per weapon keeps working through the existing lock.
- Re-open only with a new idea for the live counter (for example a hardware watchpoint on a write while firing). That is outside sprint 2.
- Caveat: the rifle count was 0 before the first shot, so the player may have had no reserve ammo. The result holds for this save state. A second run with a loaded rifle would remove the doubt, but the plan's rule treats a non-tracking rifle as NOT READABLE.
