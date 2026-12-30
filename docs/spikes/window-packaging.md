# Window packaging

Date: 2026-12-29. Tool: PyInstaller 6.22.3 in `.venv-spike` (system site
packages for `gi`), Python 3.14. Command:

```
.venv-spike/bin/pyinstaller --noconfirm --onedir --name mm-window \
  --distpath dist --workpath build --specpath packaging \
  --add-data "$PWD/assets:assets" src/mm-window.py
```

The generated `packaging/mm-window.spec` is stored with a relative
`assets` data path so the build works from any checkout.

## Frozen binary

`dist/mm-window` is 481M. Assets (fonts, no texture yet) travel inside the
bundle and the code finds them through `sys._MEIPASS`; a source run resolves
them from `assets/` next to `src/`.

`dist/mm-window/mm-window --smoke` prints all six checks and exits cleanly:

```
SMOKE_OK shell
SMOKE_OK fonts
SMOKE_OK service-tab
SMOKE_OK logs-tab
SMOKE_OK resources-tab
SMOKE_OK modes-tab
WINDOW_OK
```

The bundled Oswald, Barlow Condensed and JetBrains Mono families list under
Pango in the frozen run, so the theme renders with the shipped fonts.

## Notes

- The run prints one `Gtk-CRITICAL` line about the accessibility bus
  (`at-spi` refused the connection). The source run prints the same line, so
  it comes from the session, not from the packaging (same finding as the H3
  spike in `docs/spikes/packaging.md`).
- Size and typelib bundling of the full four-tab window were the open H3
  questions; both now check out and the RISK-007 plan B stays unneeded.
- Sprint 3 acceptance with the game open is recorded in the roadmap, not
  here.
