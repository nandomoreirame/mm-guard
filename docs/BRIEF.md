# mm-guard - Brief

> **Status:** draft
> **Created:** 2026-12-29
> **Updated:** 2026-12-29

---

## Problem (in one sentence)

Anyone playing Mad Max (2015) on Linux through Proton has no one-click way to refill health, water, fuel, nitro and ammo, or to turn on a god mode, without opening a generic memory editor and finding every address by hand.

**How it was discovered:** the author's own experience playing Mad Max on CachyOS (Steam, Proton). Each resource was found, tested in the game and automated over several sessions.
**Pain frequency:** every play session. Nitro, car health and ammo run out all the time.
**Cost of NOT solving it:** hours of repetitive farming, or third-party trainers that only run on Windows. One of them (`FuryTrainer.exe`) was analyzed and turned out to be malicious.
**Current workaround:** Cheat Engine through Wine/Proton, or a generic memory editor (GameConqueror, PINCE), with the address search redone by hand for each game version.

## Solution (in one sentence)

`mm-guard` is a user service plus a floating window that keeps and refills Mad Max's resources with one click, reading and writing the game's memory with no injection and no trainer.

## Target Audience

### Main persona

| Field | Value |
|-------|-------|
| Who they are | A Mad Max (2015) player on Linux with Steam and Proton, intermediate technical level (uses the terminal, installs packages) |
| Job to be done | Play the campaign without the repetitive resource farming and without risking the save |
| Defines success as | Opening the window, turning on the modes and playing a whole session without opening a terminal |
| Where they are today | Cheat Engine under Wine, GameConqueror or PINCE, or nothing |
| Access for testing | Yes, the author only for now (CachyOS, Proton). Other users: not yet |

### Personas out of scope

- Windows player: the Windows memory backend comes later (P2).
- Player who wants to cheat in an online game: the game is single-player and the project does not touch anything online.
- Anyone who wants the tool for other games: the MVP is Mad Max only.

## Value Proposition

### Competitive differentiator

Mad Max's addresses, signatures and locks are already found, validated in the game and wrapped in ready-made modes (god mode, jump mode, fury). A generic tool makes the player redo the memory research; `mm-guard` delivers its result.

### Versus current alternatives

| Alternative | How it solves it today | Limitation | Our answer |
|-------------|------------------------|------------|------------|
| GameConqueror (scanmem) | Interface to scan and edit values | Generic, no ready-made modes; last commit in 2024 | A ready-made Mad Max profile |
| PINCE | GDB front end for game memory, with Wine and Proton support | Built for reverse engineering; too much for someone who only wants to refill nitro | One click per resource |
| Cheat Engine 7.7 (Linux) | Third-party tables | Recent Linux version, with points to verify about access | No third-party table and no opaque executable |
| Windows trainers | Executable with hotkeys | Windows only; trust in the binary | Open source, readable code |

Sources consulted on 2026-12-29: [AlternativeTo (PINCE)](https://alternativeto.net/software/pince/) and [GamingOnLinux (Cheat Engine on Linux)](https://www.gamingonlinux.com/2026/06/cheat-engine-now-has-a-linux-version-released/comment_id=295999). These are aggregators and comments; the state of each project must be confirmed in its repository before publishing the README.

## Business Model

**Current phase:** personal, open-source project (MIT), no monetization. It is said explicitly here.

**Future phases (to explore):**

- No monetization planned. Donations or sponsorship only if a community appears, and there is none yet.

## Success Metrics

### North Star Metric

**Complete play sessions without opening a terminal:** baseline pending.

It only rises when the window really replaces the `mm-fill` command line.

### Secondary metrics

| Metric | Target | How to measure |
|--------|--------|----------------|
| Steps to install | baseline pending | count the README commands on a clean install |
| Resources read live | baseline pending | how many of the 6 Resources tab items show a real value |
| Issues from other distros | baseline pending | GitHub count after launch |

## MVP Scope (summary)

The detail lives in `MVP-SCOPE.md`. Only the boundary stays here.

### In

- Service with a separate memory layer, a JSON `status` protocol and runtime modes
- `mm-fill` CLI and a GTK4 window with 5 tabs (Resources, Modes, Save, Service, Logs)
- Own save reader, read-only
- Release binaries and `install.sh` / `uninstall.sh`
- CC0 background texture with a verified license
- README with Security

### Out

- Multiple games: per-game-version maintenance never ends
- Windows: stays behind the backend interface, as P2
- AUR package and Flatpak: distribution is source code on GitHub and a binary in the release
- Editing saves: risk of corrupting the user's save

## Timeline

| Phase | Duration | Delivery |
|-------|----------|----------|
| Verify packaging (PyInstaller) | to be set at kickoff | service and window binaries running |
| Core and protocol | to be set at kickoff | `MemoryBackend`, JSON `status`, modes |
| Window and tabs | to be set at kickoff | 5 tabs wired to the service |
| Release | to be set at kickoff | binaries, README and installer |

**Real hours available per week:** not provided. It becomes an open question for `/rpi kickoff`; an invented number does not belong here.

## Main Risks

| # | Risk | Probability | Impact | Mitigation |
|---|------|-------------|--------|------------|
| RISK-001 | The offsets only hold for this version of `MadMax.exe` | High | High | README states the tested version; signature check as P1 |
| RISK-002 | Per-weapon ammo reading was never tested | Medium | Medium | Test in the game before implementing; plan B is "No reading" |
| RISK-003 | Live convoys came from third-party logic that I only saw working | Medium | Medium | Reconfirm on the saves; plan B shows only slot, time, date and scrap |
| RISK-004 | The `cap_sys_ptrace` capability is the largest security surface | High | High | Security section, readable installer, `uninstall.sh`, capability only on the service binary |
| RISK-005 | Warner Bros. trademark: takedown request | Low | Medium | Neutral name, no game art or files, legal notice |
| RISK-006 | Nitro writes 4.0 into objects that may not belong to the player (seen in the logs) | Medium | Medium | Investigate before publishing |
| RISK-007 | Packaging PyGObject with PyInstaller may fail | Medium | High | Verify first; plan B is the window running from source |
| RISK-008 | Only tested on CachyOS | High | Medium | README says "tested only on CachyOS" and opens an issue template |
| RISK-009 | CC0 texture without a confirmed license | Low | Low | Record the photo's source and license |

## Hypotheses to Validate

| # | Hypothesis | How to validate | Sign that it is wrong |
|---|------------|-----------------|-----------------------|
| H1 | Mad Max players on Linux want a one-click panel instead of a memory editor | Publish the release and count issues, stars and reports | No use beyond the author after publishing |
| H2 | The current ammo counter and the per-weapon maximum are readable in memory | Spend one shot of each weapon and watch the value | The value changes with no pattern |

## Useful Links

- Repository: to be created (no remote yet)
- References: [PINCE](https://alternativeto.net/software/pince/), [Cheat Engine on Linux](https://www.gamingonlinux.com/2026/06/cheat-engine-now-has-a-linux-version-released/comment_id=295999), rick-thompson's save format research project (`madmax_savegame_editor_project`, no declared license)

## Notes and Additional Context

- The existing code (`mm-guard.py`, `mm-fill`, `mmptrace.py`, 22 tests) lives in `~/Games/PC/mods/madmax/tools/` and becomes the base. This is a reorganization, not a rewrite from scratch.
- The interface was designed in Paper, file "MadMax Trainer" (5 artboards of 480 px).
- Author's decision: the project will not have an AUR package. Distribution is the source code on GitHub and the binary in the release.
- No game file or art goes into the repository. The game screenshots were a style reference only.
- The save format researcher must be credited in the README, even though we are not copying their code.
