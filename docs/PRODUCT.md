# Product

## Platform

desktop (Linux): a GTK4 window plus a systemd user service and a CLI (`mm-fill`)

## Stack

Python 3.14, GTK4 and libadwaita (PyGObject), PyInstaller for the release binaries, a systemd user unit, ptrace and `/proc/<pid>/mem` behind a `MemoryBackend` interface.

## Users

A Mad Max (2015) player on Linux with Steam and Proton, at an intermediate technical level, who wants to play the campaign without the repetitive farming of nitro, car health, water, fuel and ammo.

## Product Purpose

Solve the repetitive resource farming in Mad Max on Linux, where only generic memory editors and Windows trainers of opaque origin exist. Success is opening the window, turning on the modes and playing a whole session without opening a terminal.

## Positioning

Against GameConqueror, PINCE and Cheat Engine (which are generic and require finding every address), `mm-guard` delivers Mad Max's addresses and locks already validated, in ready-made modes. The cost of the difference: it only works on this game and this version of the executable.

## Operating Context

Linux desktop, during play, in a floating window next to the game. Short use (a few clicks per session), with attention shared with the game.

## Capabilities and Constraints

- Reads and writes the game's memory with no injection, through ptrace and `/proc/<pid>/mem`.
- Requires the `cap_sys_ptrace` capability on the service binary, applied by `install.sh`.
- Single-player game; nothing online.
- The offsets only hold for the tested version of `MadMax.exe`.
- Save reading is on a copy only, never the original.
- No game files or art in the repository.

## Brand Commitments

The name is `mm-guard`; the command-line client is `mm-fill`. Tone is direct, technical and free of marketing. Code in English. The project is not affiliated with Warner Bros. or Avalanche Studios, and the game's name only appears as a compatibility description. The UI language is an open question (PRD Q5): the current design is pt-BR.

## Evidence on Hand

- 22 service tests passing today.
- Resources validated in the game by the author: nitro, car health, scrap, fury, god mode and jump.
- Save reading checked against the author's saves (slot, time, date, scrap).
- Usage metrics: baseline pending.

## Product Principles

1. **The window does not touch memory:** only the service talks to the game, which keeps the privilege in one place.
2. **Never write without checking:** every value goes through a marker and a range check; not writing beats freezing the game.
3. **Show only what is read:** where there is no reading, the text is "No reading", never an estimated number.
4. **Read-only on the save:** the player's save is not edited.
5. **Say what the installer does:** every privileged action is printed before it runs.

## Accessibility & Inclusion

Full keyboard navigation, visible focus, minimum contrast of 4.5:1, an accessible name on every icon-only control, no information by color alone and `prefers-reduced-motion` honored. UI language: see the open question above.
