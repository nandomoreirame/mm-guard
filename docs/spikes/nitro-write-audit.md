# Nitro write audit (RISK-006)

Question: why does the service log lines like `nitro: 0.04 -> 4.0` every 5 s
next to legitimate lines like `nitro: 1.283 -> 4.0`?

Method: `tools/nitro_audit.py` loads the service module and reuses its
`scan_objects`, `read_val`, `obj_ok`, `sane` and `update_mine`, sampling every
0.5 s with plain reads only (no ptrace, no writes). The user unit was stopped
during both runs. The player drove with nitro (used at least twice) for 60 s,
then stayed parked for 20 s.

## Driving run (60 s, nitro used)

```
addr         perms    n        min        max  chg marker  sane write?
0x9693ca24   rw-p    30        0.0        0.0    0   True  True  False
0x977a21b0   rw-p    10        0.0        0.0    1  False False  False
0x9780c470   rw-p    24 -2.09e-19        0.0    2   True False  False
0x97af6400   rw-p    11        0.0        0.0    0   True  True  False
0x97cf0b40   rw-p    10        0.0        0.0    0   True  True  False
0x992790c0   rw-p    30        0.0        3.0   12   True  True   True
```

Objects with max below 0.5 and `would_write` true: 0. The only object the
rule would write is `0x992790c0`, the charged one (`mine`), ranging 0.0-3.0
over 12 changes while the player boosted (no refill: the unit was stopped).

## Idle run (20 s, parked)

```
addr         perms    n        min        max  chg marker  sane write?
0x9693ca24   rw-p    11        0.0        0.0    0   True  True  False
0x973ada20   rw-p    11        0.0        0.0    0   True  True  False
0x97cd8a60   rw-p    11        0.0        0.0    0   True  True  False
0x991fc970   rw-p    11        0.0        0.0    0   True  True  False
0x992790c0   rw-p    11        3.0        3.0    0   True  True  False
```

Objects with max below 0.5 and `would_write` true: 0. The player object sits
unchanged at 3.0; the rest sit at 0.0 and the rule ignores them.

Repeat (20 s, parked sitting in the car, since the first idle run was on
foot):

```
addr         perms    n        min        max  chg marker  sane write?
0x9693ca24   rw-p    11        0.0        0.0    0   True  True  False
0x973ada20   rw-p    11        0.0        0.0    0   True  True  False
0x991fc970   rw-p    11   -1.12e-44  -1.12e-44    0   True False  False
0x992790c0   rw-p    11        3.0        3.0    0   True  True  False
```

Same picture: player object steady at 3.0, the rest at 0.0 (one denormal
filtered by `sane`), nothing the rule would write.

## Cause

Cause: PLAYER_LOW

The object that is `mine` at the end of the driving run (`0x992790c0`) has
samples at and below 0.5, down to 0.0, while the player was boosting, so the
first rule in plan order applies. The other near-zero objects stay mapped with
the marker intact (not STALE), and only the charged object moves (it is the
player's, not OTHER_VEHICLES). With the unit running, that same dip is
refilled at once, producing the logged `nitro: 0.04 -> 4.0` lines.

## Decision

No code changes: a value rule cannot separate the player's own boosting
object from a foreign one, so automatic nitro stays off by default (the
MVP-SCOPE mitigation for RISK-006). The player opts in with `--auto nitro`
or `mm-fill auto=nitro`.
