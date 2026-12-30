# mm-guard - MVP Scope

> **Status:** draft
> **Created:** 2026-12-29
> **Related documents:** BRIEF.md, PRD.md

---

## MVP Vision

### In one sentence, what the MVP does

A floating window that refills and turns on Mad Max (2015) resources with one click on Linux, installed from a release binary.

### Which hypothesis we are testing

Mad Max players on Linux with Proton prefer a ready-made panel to redoing the memory research in a generic editor (H1).

**Cheapest test:** publish the repository with the release and see whether anyone besides the author installs it and opens an issue. Before that, prove what the MVP technically depends on (H2, H3) with two small tests: spend one shot and watch the counter, and package the window with PyInstaller.

### How we will know it worked

| Signal | Target | Deadline |
|--------|--------|----------|
| The author plays a complete session using only the window | baseline pending | before publishing |
| Someone besides the author installs the release | baseline pending | after publishing |

---

## Scope: What is IN

> The priorities here match those in `PRD.md`.

### Must Have (P0) - no launch without it

| Feature | PRD ID | Why it is indispensable |
|---------|--------|-------------------------|
| Packaging, release and installation | F1 | without a binary and an installer there is no MVP for others |
| Memory layer (`MemoryBackend`) | F2 | base of the service and of Windows later |
| Service protocol (`status`, `auto=`, `jump=`) | F3 | the window depends on it for everything |
| Resources tab | F4 | the product's reason to exist |
| Modes tab | F5 | god, jump, fury, automatic modes |
| Save tab | F6 | author's decision: all 5 tabs are in the MVP |
| Service tab | F7 | without it the user cannot tell whether it is working |
| Logs tab | F8 | without it the user cannot diagnose |
| Visual identity with a CC0 texture | F9 | author's decision |
| README, Security and legal notice | F10 | an installation with privilege needs explanation |

The P0 set forms a complete vertical slice: install, open the window, refill resources, turn on modes, see the save and the logs.

### Should Have (P1) - important, can wait for v1.1

| Feature | PRD ID | Why it can wait |
|---------|--------|-----------------|
| Water and fuel reading | F11 | the refill button already works; only the reading is missing |
| Automatic save refresh | F12 | the "Refresh" button covers the case |
| Test on another distro and version check | F13 | needs a VM; the README states "tested only on CachyOS" |

### Could Have (P2) - nice to have

| Feature | PRD ID |
|---------|--------|
| Windows backend | F14 |
| Camps and relics in the Save tab | F15 |

---

## Scope: What is OUT

### Explicitly out of the MVP

| Item | Justification |
|------|---------------|
| Multiple games | each game brings its own offsets that break on every update; only comes in with profiles and after Mad Max is stable |
| AUR package and Flatpak | author's decision to distribute source and a binary; Flatpak probably blocks ptrace (not verified) |
| Editing saves | a corrupted save cannot be rebuilt; read-only |
| In-game overlay | there is no injection; writes are external |
| Hover, teleport, Legend and Griffa | they make Max fall through the floor or freeze the game |
| Knives and time of day | the game recalculates the value; the real source was not found |
| Thunderpoon in ammo | author's decision: shotgun and rifle only |

### Common temptations to avoid

| Temptation | Why it is a trap | What to do instead |
|------------|------------------|--------------------|
| Adding a new tab every week | the project never ships | move it to P1 and hold the cut |
| Using game screenshots as the background | Warner Bros. rights | use the verified CC0 texture |
| Copying third-party save reader code | the source repository has no license | write it from scratch and give credit |
| Showing invented percentages on the Resources tab | fake numbers become a trust bug | show "No reading" |

---

## Simplification Decisions

### Interface

- **Decision:** GTK4 with libadwaita in Python, fixed 480 by 480 px window.
- **Discarded:** Tauri and Qt: Tauri redoes the stack in Rust; Qt is heavy and the game only runs on Linux here.
- **Accepted consequence:** the window only runs where `gtk4`, `libadwaita` and `python-gobject` exist.

### Distribution

- **Decision:** source on GitHub and binaries in the release (PyInstaller), with `install.sh` and `uninstall.sh`.
- **Discarded:** AUR, Flatpak, AppImage: author's decision.
- **Accepted consequence:** the user downloads and runs the installer; no automatic updates.

### Permission

- **Decision:** `cap_sys_ptrace` applied only to the service binary.
- **Discarded:** copying the Python interpreter to `/usr/local/lib` with the capability: larger surface.
- **Accepted consequence:** the binary must be regenerated on every release.

### Resolved in grilling

| # | Decision | Origin | Resolution | Rationale |
|---|----------|--------|------------|-----------|
| 1 | Name and license | step 1 | `mm-guard`, MIT | already the service name; the author's other projects are MIT |
| 2 | Game scope | step 2 | Mad Max only | per-game-version maintenance |
| 3 | Installation | steps 3 and 8 | release binary and `install.sh` | no AUR by the author's decision |
| 4 | MVP tabs | step 4 | all 5 | author's decision |
| 5 | Save reader | step 5 | from scratch, with credit | source repository without a license |
| 6 | Definition of done | step 6 | author's setup | publishes without a VM of another distro |
| 7 | Background | step 7 | CC0 texture in the MVP | author's decision |
| 8 | Binary | step 8 | PyInstaller | keeps the code and the tests |

---

## Personas in the MVP

### Main persona (total focus)

Mad Max (2015) player on Linux with Proton. Every scope decision serves them.

### Personas out of the MVP

| Persona | Why they stay out |
|---------|-------------------|
| Windows player | depends on the `WindowsBackend` (F14) |
| Player of other games | the MVP is Mad Max only |

---

## Critical Flows

### Flow 1: First session

1. Download the release and run `install.sh`, approving the `pkexec` password.
2. Open the window; the Service tab shows the service active and the game detected.
3. In Resources, click "Fill all".
4. In Modes, turn on god mode and play.

**Acceptable friction:** approving the password once at install; the requirement that `gtk4` and `libadwaita` are installed.
**Unacceptable friction:** a resource that writes to the wrong memory and freezes the game; an installer that performs a privileged action without saying so.

### Flow 2: Diagnosis

1. Something does not work.
2. Open the Service tab and then Logs.
3. Copy the lines and open an issue.

**Acceptable friction:** raw text logs.
**Unacceptable friction:** no hint of what failed.

---

## MVP Stack

### Final choices

| Layer | Choice | Reason |
|-------|--------|--------|
| Language | Python 3.14 | the code and the 22 tests already exist |
| Interface | GTK4 and libadwaita (PyGObject) | native on CachyOS, no build |
| Packaging | PyInstaller 6.22.3 | produces the release binaries |
| Service | systemd user unit | already used today |
| Memory | `/proc/<pid>/mem` and ptrace, behind the `MemoryBackend` | prepares for Windows |

### What NOT to use

| Technology | Why the complexity does not pay off now |
|------------|-----------------------------------------|
| Rust and Tauri | they redo the ptrace logic and the tests |
| Flatpak | the sandbox probably blocks ptrace |
| Network socket | the file channel is enough and exposes nothing |

---

## Estimated Timeline

| Phase | Effort | Delivery |
|-------|--------|----------|
| Verify packaging | small | service and window binaries running |
| Core and protocol | medium | `MemoryBackend`, `status`, modes |
| Window and tabs | medium | 5 tabs wired to the service |
| Save and release | medium | save reader, installer, README |

### Milestones

- [ ] **M1:** PyInstaller produces the binaries and the window opens
- [ ] **M2:** JSON `status` and runtime modes, with the 22 tests green
- [ ] **M3:** the 4 service tabs (Resources, Modes, Service, Logs) wired to the service
- [ ] **M4:** Save tab with its own reader
- [ ] **M5:** release with `install.sh`, `uninstall.sh` and README

**Real hours per week:** not provided (open question Q1). The efforts above are relative, not deadlines.

---

## Definition of Done

The MVP is done when **every** box is checked.

### Functionality

- [ ] The "Fill all" button and the 6 per-item reload buttons work with the game open
- [ ] The 5 switches on the Modes tab turn on and off (god, jump, fury, automatic nitro, automatic car)
- [ ] The 5 tabs show real data; water and fuel show "No reading" by definition
- [ ] Ammo shows shotgun and rifle with current and maximum, or "No reading" if H2 fails
- [ ] The displayed scrap matches the game's
- [ ] The save reader reads all of the author's saves without error
- [ ] The author plays a complete session using only the window, without opening a terminal

### Quality

- [ ] All tests pass, including the current 22
- [ ] `ruff` (via `uvx ruff@0.14.0`) passes with no errors
- [ ] No access to `/proc` or ptrace outside the `LinuxBackend`
- [ ] Every icon-only button has an accessible name and the window is keyboard navigable

### Deploy

- [ ] GitHub release with the service, CLI and window binaries
- [ ] `getcap` shows `cap_sys_ptrace` only on the service binary
- [ ] `uninstall.sh` leaves the system with no leftovers
- [ ] README with Security and the note "tested only on CachyOS with Proton"

### Real use

- [ ] The author used the release version, not the development code, for a complete session

---

## Risks and Mitigations

| # | Risk | Probability | Impact | Mitigation | Plan B |
|---|------|-------------|--------|------------|--------|
| RISK-001 | Offsets only hold for this game version | High | High | README states the version; signature check in P1 | the resource shows "No reading" |
| RISK-002 | Per-weapon ammo is not readable | Medium | Medium | one-shot test before implementing | "No reading" on ammo |
| RISK-003 | Live convoys computed wrongly | Medium | Medium | reconfirm on the author's saves | the tab shows only slot, time, date and scrap |
| RISK-004 | `cap_sys_ptrace` is a security surface | High | High | Security section, readable installer, `uninstall.sh` | recommend running the service only during play |
| RISK-005 | Takedown request over the trademark | Low | Medium | neutral name, no game art, legal notice | rename the project |
| RISK-006 | Nitro writes to objects that are not the player's | Medium | Medium | investigate before publishing | automatic nitro off by default |
| RISK-007 | PyGObject does not package with PyInstaller | Medium | High | verify first (M1) | window from source, service as a binary |
| RISK-008 | Only tested on CachyOS | High | Medium | README and issue template | |
| RISK-009 | Texture without a confirmed license | Low | Low | record source and license | solid graphite background |
| RISK-010 | The project never ends | Medium | High | countable Definition of Done and an emergency cut: without the Save tab it still ships | publish the 4 tabs and leave Save for v1.1 |

---

## Hypotheses to Validate

| # | Hypothesis | How to validate | Refutation signal |
|---|------------|-----------------|-------------------|
| H1 | Other players want the panel | publish and watch issues and stars | no use after publishing |
| H2 | Current and maximum ammo are readable | spend one shot of each weapon | the value changes with no pattern |
| H3 | PyInstaller packages PyGObject with GTK4 | build the binary and open it | missing typelib or crash |

---

## Post-MVP Next Steps

### v1.1 (quick wins)

- Water and fuel reading (F11)
- Automatic save refresh (F12)
- Test on another distro and version check (F13)

### v1.2

- Camps and relics in the Save tab (F15)

### v2.0 (expansion)

- Windows backend (F14), with the window in Tauri if GTK4 does not package there
- Profiles for other games, if there is demand

---

## Golden Rule

> "Can I validate that a Mad Max player on Linux uses a ready-made panel WITHOUT this feature?"

If the answer is yes, the feature does not go in the MVP.

## Launch Foundations

- [ ] (Web only) Not applicable: no web surface.
- [ ] App icon for the `.desktop` file: use an identity of our own, never the game's art.
- [ ] All motion honors `prefers-reduced-motion`, with a static path.
- [ ] CI runs the tests on every push or pull request.
- [ ] Dependabot or Renovate scans the dependencies.
- [ ] Secrets stay out of tracked files.
- [ ] The README commands run from a clean documented setup.
