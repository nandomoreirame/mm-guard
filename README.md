# mm-guard

Keep boost (nitro), car, health, water, fuel and ammo topped up in Mad Max (2015) on Linux with Proton.

![The mm-guard window: cards for health, water, ammo, car, fuel and boost, a Fill all button, a Reload button and scrap buttons.](screenshots/resources.png)

> **Status: alpha.** It works on the author's machine, against one build of `MadMax.exe`. The service installer is not written yet, so the service is set up by hand (see [Install](#install)).

## Why

Mad Max's campaign asks you to farm boost, water, fuel, ammo and scrap again and again. On Linux the usual answer is a generic memory editor (GameConqueror, PINCE, Cheat Engine under Wine), where you hunt every address yourself, or a Windows trainer of unknown origin that you run next to your Steam account. Both cost time, and the first one makes you repeat the search whenever the game changes.

`mm-guard` ships the addresses and the safety checks already worked out for this one game, behind a small window. The cost of that choice: it only works on Mad Max, and only on a tested build of `MadMax.exe`.

## Features

- Fill health, water, car, fuel, boost and ammo with one click, or all of them at once.
- Leave automatic modes on: the boost stays full, refilled at once; car repair and health recover slowly, ammo and fuel stay topped up; god mode, 4x jump, fury and the fast harpoon reload are one switch each.
- Add scrap in fixed steps (+500, +1K, +5K, +10K).
- Open every skill slot at Griffa and give the tokens to fill them, from the command line (`mm-fill rank=max`, `mm-fill tokens=150`).
- Hide a whole kind of marker on the map (scarecrows, death runs, dig sites, legend, sniper, treasure, intel and dig encounters, minefields, dismantled camps and plain encounters) with one switch, and show them again.
- See what the game holds. Each card shows a percentage, the ammo card shows the count per weapon, and a missing reading says "No reading" instead of a guess.
- Never write blind: every write checks a marker and a value range first, and a failed check writes nothing.
- Control it from your phone: turn on the phone panel in the window, scan the QR code, and use the same controls over Tailscale.
- No injection into the game process. The only network surface is the phone panel, which is off until you turn it on (see [Security](#security)).

## Install

You need Linux with a systemd user session, Mad Max running through Proton, and Python 3.14. The phone panel also needs Tailscale (on the PC and on the phone) and the `qrencode` package (`pacman -S qrencode`). Building the window also needs GTK 4, libadwaita and PyGObject (tested with GTK 4.24, libadwaita 1.10 and PyGObject 3.58), plus Node 22 or newer with pnpm to build the phone panel page.

**1. The window.** Pick one.

- *From a release* (tested on CachyOS; it should work on Arch-based distros): download `mm-guard-<tag>-linux-x86_64.tar.gz` and its `.sha256` from the [releases page](https://github.com/nandomoreirame/mm-guard/releases), check it, and run the window from the extracted folder:

  ```sh
  sha256sum -c mm-guard-<tag>-linux-x86_64.tar.gz.sha256
  tar -xzf mm-guard-<tag>-linux-x86_64.tar.gz
  cd mm-guard-<tag>-linux-x86_64
  window/mm-window
  ```

  The tarball is built on Arch Linux because the bundle carries the build machine's GTK libraries; on another distro, build from source.

- *From source*, from a clone of this repository:

  ```sh
  tools/install.sh
  ```

  This builds the window with PyInstaller and installs it for your user, with no root: the binary in `~/.local/lib/mm-guard-window`, a `mm-window` link in `~/.local/bin`, and an "MM-Guard" entry with an icon in your launcher. `tools/install.sh --help` lists the other options.

**2. The service.** The service holds the only privilege: a root-owned copy of Python that has `CAP_SYS_PTRACE`. There is no installer for it yet, so these are the steps the author runs. They have not been tested on a clean machine.

```sh
sudo install -d -m 755 /usr/local/lib/mm-guard
sudo install -m 755 "$(readlink -f /usr/bin/python3)" /usr/local/lib/mm-guard/python3
sudo setcap cap_sys_ptrace=ep /usr/local/lib/mm-guard/python3
sudo sh tools/dev-install.sh

mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/mm-guard.service <<'EOF'
[Unit]
Description=Mad Max: godmode (with 4x jump) and every automatic mode on demand, switched by the mm-guard window or mm-fill

[Service]
ExecStart=/usr/local/lib/mm-guard/python3 -I /usr/local/lib/mm-guard/mm-guard.py --auto
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now mm-guard
```

Run the first four commands from the extracted tarball or from a clone: both have `tools/dev-install.sh`. Re-run `sudo sh tools/dev-install.sh` and `systemctl --user restart mm-guard` after you update the service code.

## Usage

Start the game, load a save, then open **MM-Guard** from your launcher (or run `mm-window`). The dot in the footer turns amber when the service sees the game.

- **Resources:** click a card to fill that item, or **Fill all**. **Reload** reads the game again and never writes.
- **Modes:** god mode (Max and the car indestructible, which turns off automatic health and car repair), 4x jump, fury and the fast harpoon reload, plus the automatic switches: health, ammo, car repair, fuel and fast boost refill. The service starts with every automatic mode off; the window turns each one on.
- **Map:** one switch per marker type to hide on the map and the minimap (eleven kinds for now). It only hides markers you have already found; turning a switch off shows them again.
- **Footer:** the status, and a button that opens the service page (start, stop, restart).
- **Logs** and **About** are the icons at the top right. About shows the version, the author with a link to the source code, whether your `MadMax.exe` build is one that was tested, and the language of the window. The top of the window shows the slot and the time of the save the game is running (the save written last).

- **Phone panel (Service page):** **Turn on** starts a small web server for your user and shows its address with a QR code. Scan it with a phone that is on the same Tailscale tailnet. It has the same fill buttons, switches and map toggles as the window. **Turn off**, or closing the window, stops it. It needs `qrencode` for the QR code (without it the address is still shown) and Tailscale on the PC and on the phone.

The same service answers a small command line client, `src/mm-fill`:

```sh
src/mm-fill                  # fill everything
src/mm-fill water health     # only water and health
src/mm-fill scrap=5000       # add 5000 scrap
src/mm-fill auto=nitro,car   # keep the boost full, keep the car repaired
src/mm-fill status           # service, game, modes and values as JSON
```

Griffa works in three steps. Run `mm-fill rank=max` (the Legend rank decides how many skill slots are open), then `mm-fill tokens=150` (the skills take what they can, about a hundred in all), then meet Griffa and trade. The trade will not confirm while a balance is left that no skill can take: with the trade still open, run `mm-fill tokens=settle`, which reads the balance from the screen and takes it off. Use a copy of your save: the rank and the skills stay in the save once you save the game.

`src/mm-fill --help` lists every resource and mode. The service and the CLI speak English; the window has English and Portuguese (it follows your locale until you pick one in About, which restarts the window).

## Screenshots

| Modes | Map |
|---|---|
| ![The Modes page: switches for god mode, always in fury, automatic health, ammo, car repair and fuel, fast boost refill, fast harpoon reload and high jump mode.](screenshots/modes.png) | ![The Map page: one switch per kind of marker to hide on the map and the minimap.](screenshots/map.png) |

| Service | Logs |
|---|---|
| ![The Service page: service state, game process, readable values and the reinstall button.](screenshots/service.png) | ![The Logs page: the service journal with All, Commands and Errors filters and a Copy button.](screenshots/logs.png) |

| About |
|---|
| ![The About page: version, license, author and source code link, game build and whether that build was tested.](screenshots/about.png) |

## How it works

Three parts, one rule: only the service touches game memory.

- **Service** (`src/mm-guard.py`): waits for `MadMax.exe`, finds the objects it needs with plain memory scans where the game's data allows it and, where it does not, with a short hardware-breakpoint capture through `ptrace`. It checks a marker before every write.
- **Window** (`src/mm_window/`, GTK 4 with libadwaita) and **CLI** (`src/mm-fill`): ask the service for a status or a fill through files in `$XDG_RUNTIME_DIR/mm-guard`. They never read memory.
- **Phone panel** (`src/mm_web/`, page in `web/`): a web server the window starts as a child process on request. It speaks to the service through the same files and never touches game memory.
- **Backend** (`src/linux_backend.py`): the only code that uses `/proc` and `ptrace`, behind the `MemoryBackend` interface in `src/memory_backend.py`.

Some values (water, fuel, scrap, ammo, health, boost) are found by scanning for their records, so a Reload can find them without any action in the game. Others are captured when you fill them. Details and the reasoning are in [docs/PRD.md](docs/PRD.md) and [docs/spikes/](docs/spikes/).

## Development

Tests are plain Python, with no pytest. Each file prints `ok <name>` lines and an `*_OK` marker.

```sh
for f in tests/test_*.py; do python3 "$f"; done
python3 src/mm-window.py --smoke         # window checks; needs a Wayland or X11 display
tools/dev-preview.sh --page map        # the window from source against the real service (--fake needs no game)
cd web && pnpm install && pnpm test && pnpm lint && pnpm build   # the phone panel page (writes web/dist)
```

The tests and the fake window need no game. `tools/dev-install.sh` copies only the three service files to `/usr/local/lib/mm-guard`.

## Security

- **Network:** the service, the CLI and the window talk through files in `$XDG_RUNTIME_DIR/mm-guard`, a directory created with mode `0700` (it falls back to `/tmp/mm-guard` only when that variable is missing). The service opens no socket and makes no request. The one exception is the phone panel, below.
- **Phone panel (off by default):** turning it on opens one TCP port (8787) on the Tailscale address only, in a process of your user without `CAP_SYS_PTRACE`. It never listens on `0.0.0.0` or on your LAN address, and it refuses to start when Tailscale is down. Every request must come from a Tailscale address, the `Host` header must be this machine's Tailscale address or name (this stops DNS rebinding), a `POST` with a foreign `Origin` is refused, and a command must be JSON of at most 4 KB. There is no password: any device of your tailnet that can reach the port can control the game while it is on, so restrict it with a Tailscale ACL on a shared tailnet. It sends only a closed list of commands that mirrors `mm-fill`; anything else is a `400` and never reaches the service. The QR code is made by the `qrencode` program, which receives the address on its standard input. The panel stops when you turn it off or close the window.
- **What it writes:** the memory of `MadMax.exe`, owned by your user, through `/proc/<pid>/mem` and `ptrace`. Only the service does it, and only after a marker and range check. It never edits your save.
- **Privilege:** the service runs a root-owned copy of Python with `cap_sys_ptrace=ep` in `/usr/local/lib/mm-guard`. Anyone who can run that copy gets `CAP_SYS_PTRACE` and can attach to other processes of the same user. Keep the directory root-owned, use this on a machine you trust, and remove the capability with `sudo rm -r /usr/local/lib/mm-guard` when you stop using it.
- **Installers:** `tools/install.sh` needs no root. `tools/dev-install.sh` needs root and copies three files into `/usr/local/lib/mm-guard`; it does not touch the interpreter or the capability.
- **Scope:** it is meant for the single-player game. Do not use it online.
- **Reporting:** for a security problem, use a private security advisory on the GitHub repository; for anything else, open an issue.

## Repository scope

This repository holds code, tests, icons drawn for this project and documents. It holds no game file, no game art and no save. It is not affiliated with Warner Bros. or Avalanche Studios; the game's name appears only to say what it works with.

## Contributing

Issues and pull requests are welcome. Run the tests above before you send a change, and write commits as [Conventional Commits](https://www.conventionalcommits.org/). Offsets only hold for a tested build of `MadMax.exe`, so a report about another build is most useful with the build id shown in the About tab.

## License

[MIT](LICENSE).
