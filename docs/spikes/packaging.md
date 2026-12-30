# Spike: packaging (H4 capability, H3 window)

Date: 2026-12-29. Tool: PyInstaller 6.22.3 in `.venv-spike`, system Python 3.14.10. Code: `spikes/packaging/`.

## H4: file capability on a PyInstaller binary

`ptrace_probe.py` attaches to a non-descendant process with `PTRACE_ATTACH` and runs `pgrep -x systemd`. Each build got `setcap cap_sys_ptrace=ep` through `pkexec`.

| Build | Capability | ptrace result | pgrep result |
|---|---|---|---|
| `onedir` | `cap_sys_ptrace=ep` | `PTRACE_OK` | `PGREP_OK` |
| `onefile` | `cap_sys_ptrace=ep` | `PTRACE_OK` | `PGREP_OK` |
| plain `python3` (control, no capability) | none | `PTRACE_FAIL Operation not permitted` | `PGREP_OK` |

Result: **H4 refuted.** The capability works on both `onedir` and `onefile`. The control proves the capability, not `ptrace_scope`, grants the attach. Decision: ship the service as a PyInstaller binary with the capability set on it. Prefer `onedir` for the service: it starts faster and avoids unpacking to `/tmp` on every start. `onefile` stays a valid fallback.

Caveat: `setcap` takes one capability and one file per pair, so with two files give `cap file cap file`.

## Real service and CLI

| Artifact | Build | Check | Result |
|---|---|---|---|
| `mm-guard.py` + `mmptrace.py` | `onedir` | game closed, unit stopped, `timeout 5 mm-guard` | `EXIT=124` (alive for 5 s, no traceback) |
| `mm-fill` | `onefile` | `mm-fill --help` | prints `mm-fill: completa recursos do Mad Max agora, ...` |

The service build had no capability in this check. It proves the build starts, not that it can trace the game. The capability on the real service binary is part of the install step (sprint 5).

## H3: GTK4 and libadwaita window

`window_smoke.py` opens an `Adw.ApplicationWindow`, quits after 800 ms and prints `WINDOW_OK`. It runs from `.venv-spike` (system site packages give it `gi`).

| Variant | Flags | Build | Run |
|---|---|---|---|
| 1 | default hook | OK | `EXIT=0`, `WINDOW_OK` |

Variants 2 and 3 (`--collect-all gi`, `--collect-submodules gi`) were not needed.

Result: **H3 confirmed.** The window packages with the default PyInstaller hook as `onedir` and runs in the Wayland session. The run prints a `Gtk-CRITICAL` line about the accessibility bus (`at-spi` refused the connection); the source run prints the same, so it is the session, not the packaging.

Decision: the window can ship as a binary. Plan B of RISK-007 (window runs from source) is not needed. Size and typelib bundling of the real window with tabs are checked again in sprint 3.
