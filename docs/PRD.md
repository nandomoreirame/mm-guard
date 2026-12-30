# mm-guard - PRD

> **Status:** draft
> **Created:** 2026-12-29
> **Updated:** 2026-12-29
> **Related documents:** BRIEF.md, MVP-SCOPE.md

---

> **Contract with `/rpi kickoff`:** the **Features** section declares each feature with an ID `F1..Fn` and a priority `P0`/`P1`/`P2`. The priorities here do not contradict those in `MVP-SCOPE.md`.

> **Note on UI strings:** the current Paper design is in Brazilian Portuguese. This document describes UI text in English (for example, the "No reading" placeholder). Whether the shipped UI stays pt-BR or gets i18n is an open question (Q5).

---

## Overview

### Vision

A floating panel that lets any Mad Max player on Linux keep the game's resources full with one click, with no memory editor and no trainer.

### Problem Statement

Mad Max (2015) has resources that run out all the time: nitro, car health, water, fuel and ammo. On Linux the game runs through Proton, and the tools that exist are generic memory editors (GameConqueror, PINCE, Cheat Engine). They require the player to find every address, redo the search at every restart and understand what is being written. Ready-made trainers are Windows executables of opaque origin; the author analyzed one of them and it was malicious.

The author already solved this for themselves: they found the addresses, validated the locks in the game and built a user service (`mm-guard`) with a command-line client (`mm-fill`). What is missing is making it usable without a terminal and distributable to other people, with a window, an installer and a README that explains the risks.

### Goals

| # | Goal | How to measure |
|---|------|----------------|
| G1 | Operate every resource without opening a terminal | a complete play session using only the window (baseline pending) |
| G2 | Install in a few steps from the release | README steps on a clean machine (baseline pending) |
| G3 | Show real values from the game and from the save | Resources and Save tab items with real data |
| G4 | Be auditable and safe to install | complete Security section and an `uninstall.sh` that undoes everything |

### Non-Goals

- Supporting other games: each game brings its own offsets and maintenance on every update.
- Running on Windows in the MVP: the Windows memory backend is P2.
- Editing or rewriting saves: read-only, so a user's save is never corrupted.
- An in-game overlay: there is no injection; writes are external.
- Online cheating: the game is single-player and the project touches nothing online.
- Resources the game recalculates or that break the world: time of day, knives, teleport, hover, Legend and Griffa.

### Invariants

| ID | Invariant | Why it holds |
|----|-----------|--------------|
| INV1 | The window never accesses the game's memory; it only talks to the service | keeps ptrace and privileges in a single place |
| INV2 | No write happens without a sanity check (marker and value range) | a scan that wrote into freed memory already froze the game once |
| INV3 | The save reader only reads and only opens a copy | a corrupted save cannot be rebuilt |
| INV4 | No game file, art or screenshot goes into the repository | Warner Bros. rights and takedown risk |
| INV5 | All access to `/proc`, `ptrace` and `setcap` stays inside the `LinuxBackend` | allows the `WindowsBackend` later without touching the logic |
| INV6 | ptrace only traces the thread that hits the instruction, in short windows, and always releases | tracing all threads for long froze the game twice |

### Not claimed

- This PRD does not claim the project works on other distros, on other versions of `MadMax.exe` or outside Proton.
- It does not claim per-weapon ammo is readable (hypothesis H2, not tested yet).
- It does not claim the save's live convoys are computed correctly (RISK-003).
- It does not claim an approved roadmap or a business model.

---

## User Personas

### Persona 1: Mad Max player on Linux

| Field | Value |
|-------|-------|
| Context | Plays the Mad Max (2015) campaign through Steam with Proton, on the desktop |
| Technical level | Intermediate: uses the terminal, installs packages, reads a script before running it |
| Job to be done | Play without the repetitive resource farming |
| Current frustration | Finding memory addresses by hand, or trusting an unknown trainer |
| Defines success as | Opening the window, turning on the modes and playing without touching the terminal |
| Expected usage frequency | Every play session |

### Persona 2: Windows player (post-MVP)

Out of the MVP. Depends on the `WindowsBackend` (F14).

---

## User Stories

### Mad Max player on Linux

**US-001**: As a player, I want to install `mm-guard` from the release so I can use the window without assembling anything by hand.

- **Priority:** P0
- **Feature:** F1
- **Acceptance criteria:**
  - [ ] The release binaries run on CachyOS without Python installed, for the service and the CLI
  - [ ] `install.sh` applies the capability only to the service binary and explains every step
  - [ ] `uninstall.sh` removes the binaries, the unit and the capability

**US-002**: As a player, I want to refill one specific resource, or all of them, with one click.

- **Priority:** P0
- **Feature:** F4
- **Acceptance criteria:**
  - [ ] Each item has its own reload button, separate from "Fill all"
  - [ ] The result appears in the window and in the log

**US-003**: As a player, I want to see how much health, nitro, car and ammo I have before clicking.

- **Priority:** P0
- **Feature:** F4
- **Acceptance criteria:**
  - [ ] Health and car show a percentage; nitro shows "N of 4"
  - [ ] Ammo shows the count per weapon (shotgun, rifle and Thunderpoon), or "No reading" if H2 fails
  - [ ] Water and fuel show "No reading" in the MVP

**US-004**: As a player, I want to turn modes on and off (god, jump, fury, fast harpoon reload, and automatic health, ammo, car, fuel and boost) without restarting the service.

- **Priority:** P0
- **Feature:** F3, F5
- **Acceptance criteria:**
  - [ ] Each switch changes the state within 1 second and is reflected in `status`
  - [ ] "Rise (m)" only appears with jump mode on

**US-005**: As a player, I want to see my current save's data to know progress and scrap without opening the game.

- **Priority:** P0
- **Feature:** F6
- **Acceptance criteria:**
  - [ ] Shows the save's slot, play time, date, scrap and live convoys
  - [ ] Lists the other slots with hours, date and scrap
  - [ ] The "Refresh" button rereads the file

**US-006**: As a player, I want to see the service state and the logs to understand why something did not work.

- **Priority:** P0
- **Feature:** F7, F8
- **Acceptance criteria:**
  - [ ] The Service tab shows whether the service and the game are running, and has Restart, Stop and Reinstall
  - [ ] The Logs tab shows the lines from `journalctl --user -u mm-guard`, with filters and Copy

---

## Features

### F1: Packaging, release and installation

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** none
- **User stories:** US-001

**Description**

Release binaries built with PyInstaller: one for the service and CLI (no GTK) and another for the window (uses the system's `gtk4`, `libadwaita` and `python-gobject`). `install.sh` places the service binary, applies `cap_sys_ptrace` to it, installs the systemd user unit and enables the service. `uninstall.sh` undoes everything.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F1.1 | WHEN the first roadmap item runs THEN the system SHALL prove that PyInstaller packages the service, the CLI and the window, before any other task |
| F1.2 | WHEN the user runs `install.sh` THEN the system SHALL print each privileged action before executing it and ask for the password through `pkexec` |
| F1.3 | WHEN the user runs `uninstall.sh` THEN the system SHALL remove the binaries, the unit and the `cap_sys_ptrace` capability |
| F1.4 | WHEN packaging the window fails THEN the system SHALL keep the service and the CLI as binaries and document the window running from source |

**Acceptance criteria**

- [ ] Binaries run on CachyOS
- [ ] `getcap` shows the capability only on the service binary
- [ ] `uninstall.sh` leaves the system with no leftovers

**Out of scope for this feature**

- AUR package, Flatpak and AppImage: the author decided to distribute only source and a release binary.

### F2: Memory layer (`MemoryBackend`)

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** none
- **User stories:** US-002, US-003

**Description**

An interface with `find_pid`, `read`, `write`, `scan` and `capture_breakpoints`. The `LinuxBackend` receives the current `/proc/<pid>/mem` and `mmptrace.py` code. The service depends only on the interface. The test backend (`FakeMem`) remains valid.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F2.1 | WHEN the service reads or writes memory THEN the system SHALL use only the `MemoryBackend` interface |
| F2.2 | WHEN the service writes THEN the system SHALL check the marker or fingerprint and the value range before each write (the pointer chain and value floor for the car, the global byte for godmode), and the backend SHALL only move bytes (INV2) |
| F2.3 | WHEN a hardware breakpoint is used THEN the system SHALL trace only the thread that hits it and release it at the end (INV6) |

**Acceptance criteria**

- [ ] The current 22 tests pass with no change in behavior
- [ ] No access to `/proc` or `ptrace` outside the `LinuxBackend`

**Out of scope for this feature**

- `WindowsBackend` (F14).

### F3: Service protocol

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F2
- **User stories:** US-004

**Description**

The service accepts `auto=nitro,car,heal` and `auto=off` at runtime, `jump=on|off` as its own mode (separate from god mode), `harpoon=on|off` and `hide=` for map markers, and answers `status` in JSON.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F3.1 | WHEN a `status` request arrives THEN the system SHALL answer JSON with the state of the service, the game, the modes and the values read |
| F3.2 | WHEN an `auto=` request arrives THEN the system SHALL turn the automatic modes on or off without restarting |
| F3.3 | WHEN `jump=on` THEN the system SHALL turn on the 4x jump and `up=N` |
| F3.4 | WHEN `mm-fill` runs with `--json` THEN the system SHALL print the raw response |

**Acceptance criteria**

- [ ] `status` carries `service`, `game`, `modes`, `values` and `last_result`
- [ ] God mode no longer turns on the jump; the jump is independent

**Out of scope for this feature**

- Request authentication: the channel is a file in `$XDG_RUNTIME_DIR`, readable only by the user.

### F4: Resources tab

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F3
- **User stories:** US-002, US-003

**Description**

"Fill all" and a reload button per item (Health, Nitro, Car, Water, Fuel, Ammo). Health, nitro and car show the live value; ammo shows the count per weapon (shotgun, rifle and Thunderpoon); water and fuel show "No reading". Scrap shows the total and a field to add to it.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F4.1 | WHEN the user clicks "Fill all" THEN the system SHALL run the service's `all` |
| F4.2 | WHEN the user clicks an item's button THEN the system SHALL refill only that item |
| F4.3 | WHEN the user enters an amount and clicks "Add" THEN the system SHALL add it to scrap (default 5000, cap 999999) |
| F4.4 | WHEN an item's value was not found THEN the system SHALL show "No reading" instead of a number |

**Acceptance criteria**

- [ ] Each reload button shows its result in the log
- [ ] The scrap total matches what the game displays

**Out of scope for this feature**

- Thunderpoon in the ammo block (author's decision) and a percentage for water and fuel (P1).

### F5: Modes tab

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F3
- **User stories:** US-004

**Description**

Switches for God mode (Max and the car indestructible, the car health kept at 100%), Jump mode (4x jump, with the "Rise (m)" field), Constant fury, Automatic health, ammo, car repair and fuel, Fast boost refill and Fast harpoon reload.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F5.1 | WHEN god mode turns on THEN the system SHALL turn on invulnerability, keep the car health at 100% and fill nothing else, and the system SHALL turn off and disable automatic health and automatic car repair |
| F5.2 | WHEN jump mode turns on THEN the system SHALL show the "Rise (m)" field and button |
| F5.3 | WHEN constant fury turns on THEN the system SHALL recapture the address every 2 seconds |
| F5.4 | WHEN automatic health or automatic car repair is on THEN the system SHALL raise the value by 2% per second, starting below 90% for the car |
| F5.5 | WHEN fast boost refill is on THEN the system SHALL refill the boost to the capacity the game showed as soon as any charge is spent |
| F5.6 | WHEN fast harpoon reload is on THEN the system SHALL write 0 into the reload time of the harpoon data and, when it turns off, the system SHALL restore the original time |

**Acceptance criteria**

- [ ] Each switch reflects the service's real state

**Out of scope for this feature**

- Fury triggered by low health (dropped), hover (makes Max fall through the floor).

### F6: Save tab

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** none
- **User stories:** US-005

**Description**

A save reader written from scratch, read-only, working on a copy of the file. Shows slot, play time, date, scrap, live convoys and a table of the other slots. The format research is credited to rick-thompson.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F6.1 | WHEN the user opens the tab THEN the system SHALL read a copy of the `GameSaveNN.sav` files and never the original |
| F6.2 | WHEN the user clicks "Refresh" THEN the system SHALL reread the files |
| F6.3 | WHEN the checksum or the format does not match THEN the system SHALL show the slot as "Not read" instead of wrong data |

**Acceptance criteria**

- [ ] Slot, time, date and scrap values match those of `madmax_save.py info` on the author's saves
- [ ] Live convoys match `convoy.py list`, or the line disappears (RISK-003)

**Out of scope for this feature**

- Writing to the save, camps and relics (F15).

### F7: Service tab

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F1, F3
- **User stories:** US-006

**Description**

Service state (Active or Stopped) with Restart and Stop, the detected `MadMax.exe` process, the objects found, and the Installation block with "Reinstall" and the warning that it asks for the system password.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F7.1 | WHEN the service is stopped THEN the system SHALL show "Stopped" and a button to start it |
| F7.2 | WHEN the game is not running THEN the system SHALL show "Game closed" |

**Acceptance criteria**

- [ ] Restart and Stop act on the user service through `systemctl --user`

**Out of scope for this feature**

- Game version verification (P1).

### F8: Logs tab

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F7
- **User stories:** US-006

**Description**

A log panel for `journalctl --user -u mm-guard`, with All, Commands and Errors filters and a Copy button. Newest first, in a monospaced font.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F8.1 | WHEN the tab is open THEN the system SHALL append new lines live |
| F8.2 | WHEN the user picks a filter THEN the system SHALL show only the lines of that kind |
| F8.3 | WHEN the user clicks Copy THEN the system SHALL copy the visible lines |

**Acceptance criteria**

- [ ] Errors stand out and `mm-fill` commands appear under "Commands"

**Out of scope for this feature**

- Exporting to a file and text search.

### F9: Visual identity with a CC0 texture

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** none
- **User stories:** (cross-cutting)

**Description**

The window uses the graphite and amber palette, open fonts (Oswald, Barlow Condensed, JetBrains Mono) and a public-domain or CC0 background texture, with its source and license recorded.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F9.1 | WHEN a background image is chosen THEN the system SHALL record source, author and license in the repository |
| F9.2 | WHEN the license is not confirmed THEN the system SHALL use the solid graphite background |

**Acceptance criteria**

- [ ] No game art or screenshot in the repository (INV4)

**Out of scope for this feature**

- Light theme.

### F10: README, Security and legal notice

- **Priority:** P0
- **Persona:** Mad Max player on Linux
- **Depends on:** F1
- **User stories:** US-001

**Description**

A README that opens with the problem, shows the installation, documents the risk surface (the `cap_sys_ptrace` capability, writing into another process's memory, the file-based channel) and carries the notice that the project is not affiliated with Warner Bros. or Avalanche, does not redistribute game files and is single-player.

**Functional requirements**

| # | Requirement |
|---|-------------|
| F10.1 | WHEN the README is read THEN the system SHALL open with the problem before the features |
| F10.2 | WHEN the Security section is read THEN the system SHALL list every network and privilege surface |
| F10.3 | WHEN the README cites the tested version THEN the system SHALL say "tested only on CachyOS with Proton" |

**Acceptance criteria**

- [ ] Credits to the save format researcher and to the sources consulted

**Out of scope for this feature**

- Documentation site and landing page.

### F11: Water and fuel reading

- **Priority:** P1
- **Depends on:** F3

Find both by fingerprint scan (water already has one, `{8:8}`; fuel does not) and show the percentage.

### F12: Automatic save refresh

- **Priority:** P1
- **Depends on:** F6

Watch the save files and update the tab by itself, in place of the manual button.

### F13: Test on another distro and version check

- **Priority:** P1
- **Depends on:** F1

Test on Fedora or Ubuntu and check the `MadMax.exe` version by hash or signature, so the Service tab says "Compatible" based on fact.

### F14: Windows backend

- **Priority:** P2
- **Depends on:** F2

`WindowsBackend` with `ReadProcessMemory`, `WriteProcessMemory` and `SetThreadContext`, and a background process in place of systemd. The window switches to Tauri if GTK4 does not package well there.

### F15: Camps and relics in the Save tab

- **Priority:** P2
- **Depends on:** F6

Show map progress (camps, scarecrows, relics). Requires tables extracted from the game's `.arc` files.

---

### F16: Map tab

- **Priority:** P1
- **Depends on:** F3

One switch per kind of map marker (eleven kinds: scarecrows, death runs, dig sites, legend, sniper, treasure, intel and dig encounters, minefields, dismantled camps and plain encounters), plus one to hide everything. The service clears the visible flag only on markers the player has already found; turning a switch off shows them again. The offsets are valid for one game build.

---

## Technical Stack

| Layer | Technology | Version | Justification |
|-------|------------|---------|---------------|
| Language | Python | 3.14.10 (installed) | the current code is Python; rewriting in Rust delays the MVP |
| Interface | GTK4 + libadwaita via PyGObject | gtk4 4.24.2, libadwaita 1.10.0, python-gobject 3.58.2 | native on CachyOS, no build; verified on 2026-12-29 |
| Packaging | PyInstaller | 6.22.3 (PyPI, 2026-09-12; `requires_python <3.16`) | produces the release binaries; packaging PyGObject is a risk (RISK-007) |
| Service | systemd user unit | from the system | the current service already uses it |
| Permission | `cap_sys_ptrace` on the service binary | from the kernel | replaces copying the Python interpreter |
| Tests | pytest or `unittest` | to be set at kickoff | today there are 22 tests with `unittest` and `FakeMem` |

**Versions verified on:** 2026-12-29 via `pacman -Q`, `python3 --version` and [PyPI](https://pypi.org/project/pyinstaller/).

Not verified: that PyInstaller packages PyGObject with GTK4's typelibs. It is the first roadmap task (F1.1).

### What NOT to use

- Tauri or Rust: redoing the ptrace logic delays the MVP; only enters if GTK4 fails on Windows.
- Flatpak: the sandbox probably blocks ptrace into other processes (not verified).
- AUR: the author's decision.

---

## Data Models

### Request to the service (file at `$XDG_RUNTIME_DIR/mm-guard/fill`)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| command | string | yes | `all`, a resource name, `scrap=N`, `god=on|off`, `jump=on|off`, `fury=on|off`, `up=N`, `auto=a,b|off`, `status` |

### `status` response (JSON)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| service | string | yes | `active` or `stopped` |
| game | object | yes | `running` (bool) and `pid` (int or null) |
| modes | object | yes | `god`, `jump`, `fury`, `auto` (list) |
| values | object | yes | `health`, `nitro`, `car` and `scrap`, each a `{value, max}` pair; field absent when not found |
| last_result | string | no | text of the last command |

**Access rules:** only the user who owns `$XDG_RUNTIME_DIR` reads and writes.

---

## User Flows

### Flow 1: First session

1. The user downloads the release and runs `install.sh`; approves the `pkexec` password.
2. Opens the window; the Service tab shows the service active and the game detected.
3. In Resources, clicks "Fill all" and sees the result in the log.
4. In Modes, turns on god mode and plays.

**Unhappy path:** if the game is closed, the window shows "Game closed" and disables the buttons; if the capability was not applied, the Service tab shows the `journalctl` error and a "Reinstall" button.

---

## Non-Functional Requirements

### Performance

- The window refreshes `status` every 1 second without freezing the game; the service keeps the current inner-loop rate of 0.05 s to 0.2 s.
- ptrace never traces all threads for longer than a short window (INV6).

### Security

- The `cap_sys_ptrace` capability stays only on the service binary, never on a generic interpreter.
- The request channel is a file in the user's `$XDG_RUNTIME_DIR`; no network socket.
- Input validated in the service: numeric `N` with limits (`scrap` up to 999999, `up` up to 100).
- No secret in code or logs.

### Accessibility

- Full keyboard navigation, with visible focus.
- Minimum contrast of 4.5:1 for normal text.
- Accessible name on every icon-only button (the reload buttons).

### Scalability

- One game, one process, one user.

### Support

- Distro: CachyOS tested; others without guarantee.
- Viewports: fixed 480 by 480 px window, resizable down to 400 px.

---

## Integrations

### systemd user units

- **Use:** run and supervise the service
- **Authentication:** the user's session
- **Limits:** none
- **Failure mode:** without systemd, `install.sh` warns and does not install

### journald

- **Use:** source of the logs
- **Failure mode:** without access to `journalctl`, the Logs tab shows the error message

### Steam and Proton

- **Use:** the `MadMax.exe` process shows up as a Wine process
- **Failure mode:** if the process is not found, the service waits and tries again

### polkit (`pkexec`)

- **Use:** apply the capability in `install.sh` and in "Reinstall"
- **Failure mode:** a dialog that expires; the user repeats

---

## Edge Cases

| # | Scenario | Expected behavior |
|---|----------|-------------------|
| EC-001 | Game closed | Buttons disabled, "Game closed" |
| EC-002 | The game respawns the car and the addresses change | The service redoes the scan (as nitro already does) |
| EC-003 | A value read is garbage (`4e-45`) | The value is ignored and nothing is written (INV2) |
| EC-004 | Corrupted save file or a different format | Slot "Not read", no wrong data |
| EC-005 | The game zeroes the god mode byte | The service re-arms it and logs it |
| EC-006 | Two tracers on the same process | The service refuses and warns; ad-hoc ptrace requires stopping the service |
| EC-007 | Different game version | The signatures fail and the resource shows "No reading" |

---

## Hypotheses and Tests

| # | Hypothesis | Cheapest test | Confirmed if | Refuted if |
|---|------------|---------------|--------------|------------|
| H1 | Other players want the panel | Publish the release and watch issues and stars | Use beyond the author | No use after publishing |
| H2 | Current and maximum ammo are readable | Spend one shot of each weapon with the service watching | The value drops consistently | The value changes with no pattern |
| H3 | PyInstaller packages PyGObject with GTK4 | Build the binary and open it | The window opens on a system with GTK4 | Missing typelib or crash |

---

## Success Metrics

### North Star

**Complete play sessions without opening a terminal:** baseline pending.

### Per feature

| Feature | Metric | Target |
|---------|--------|--------|
| F1 | steps to install | baseline pending |
| F4 | items with a live value | baseline pending |
| F6 | slots read correctly | all of the author's saves |

---

## Open Questions

| # | Question | Origin | Blocks | Owner |
|---|----------|--------|--------|-------|
| Q1 | How many hours per week are available for the project? | BRIEF timeline | kickoff | author |
| Q2 | Which CC0 texture, from which source? | F9 | visual identity | author and agent |
| Q3 | Why does nitro write 4.0 into objects of near-zero value? Answered: the player's own object dips near zero while boosting (PLAYER_LOW, audit 2026-12-29), so automatic nitro stays off by default. | logs of 2026-12-29 | F4, RISK-006 | agent |
| Q4 | Will the project ask rick-thompson for a license, or only give credit? | step 5 decision | F6 | author |
| Q5 | Does the shipped UI stay pt-BR, or get i18n? The docs are now English and the Paper design is pt-BR | docs translation | F4 to F10 | author |

### Resolved in grilling

| # | Decision | Origin | Resolution | Rationale |
|---|----------|--------|------------|-----------|
| 1 | Project name | step 1 | `mm-guard` | already the service name, neutral |
| 2 | Game scope | step 2 | Mad Max only, with the memory layer kept separate | per-game-version maintenance never ends |
| 3 | Distribution | steps 3 and 8 | source on GitHub and a release binary, no AUR | author's decision |
| 4 | MVP cut | step 4 | all 5 tabs in the MVP | author's decision |
| 5 | Save reader | step 5 | from scratch, with credit | the source repository declares no license |
| 6 | Definition of done | step 6 | works on the author's setup | publishes without a VM of another distro |
| 7 | Window background | step 7 | CC0 texture already in the MVP | author's decision |
| 8 | Binary | step 8 | Python with PyInstaller | keeps the code and the tests |

---

## References

- Competitor analysis: [AlternativeTo, PINCE](https://alternativeto.net/software/pince/); [GamingOnLinux, Cheat Engine on Linux](https://www.gamingonlinux.com/2026/06/cheat-engine-now-has-a-linux-version-released/comment_id=295999)
- Research and interviews: the `madmax` session (the project's investigation log)
- Design references: the Paper file "MadMax Trainer"; style inspired by the game's menu, with no use of game art
