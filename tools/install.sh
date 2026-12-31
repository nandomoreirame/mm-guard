#!/bin/sh
# Build the mm-guard window and install it for the current user (no root).
#
#   tools/install.sh              build, then install the window, icon and launcher entry
#   tools/install.sh --no-build   install the existing dist/mm-window
#   tools/install.sh --service    also install and restart the service (asks for polkit)
#   tools/install.sh --uninstall  remove what this script installed
#
# PREFIX (default ~/.local) moves everything, which is handy for a dry run.
set -e

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PREFIX=${PREFIX:-$HOME/.local}
LIB="$PREFIX/lib/mm-guard-window"
BIN="$PREFIX/bin/mm-window"
ICONS="$PREFIX/share/icons/hicolor"
ICON="$ICONS/scalable/apps/mm-guard.svg"
DESKTOP="$PREFIX/share/applications/mm-guard.desktop"

build=1
service=0
for arg in "$@"; do
    case "$arg" in
        --no-build) build=0 ;;
        --service) service=1 ;;
        --uninstall)
            rm -rf "$LIB" "$BIN" "$ICON" "$DESKTOP"
            for size in 48 64 128 256 512; do
                rm -f "$ICONS/${size}x${size}/apps/mm-guard.png"
            done
            echo "removed mm-guard window, icon and launcher entry"
            exit 0 ;;
        -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

if [ "$build" = 1 ]; then
    PY="$ROOT/.venv-spike/bin/python"
    if [ ! -x "$PY" ]; then
        echo "creating the build environment (.venv-spike)"
        /usr/bin/python3 -m venv --system-site-packages "$ROOT/.venv-spike"
        "$PY" -m pip install pyinstaller
    fi
    if [ ! -f "$ROOT/web/dist/index.html" ]; then
        echo "building the phone panel page (web/dist)"
        (cd "$ROOT/web" && pnpm install --frozen-lockfile && pnpm build)
    fi
    echo "building dist/mm-window (this takes a couple of minutes)"
    "$PY" -m PyInstaller --noconfirm --distpath "$ROOT/dist" \
        --workpath "$ROOT/build" "$ROOT/packaging/mm-window.spec"
fi

[ -x "$ROOT/dist/mm-window/mm-window" ] || {
    echo "dist/mm-window/mm-window not found: run without --no-build" >&2
    exit 1
}

rm -rf "$LIB"
mkdir -p "$LIB" "$PREFIX/bin" "$(dirname "$ICON")" "$(dirname "$DESKTOP")"
cp -a "$ROOT/dist/mm-window/." "$LIB/"
ln -sf "$LIB/mm-window" "$BIN"
install -m 644 "$ROOT/assets/icons/hicolor/scalable/apps/mm-guard.svg" "$ICON"
# Launchers that skip SVG themes read PNGs: render them when rsvg-convert exists, and
# point the entry at the largest file so any launcher finds it.
ICON_REF="$ICON"
if command -v rsvg-convert >/dev/null 2>&1; then
    for size in 48 64 128 256 512; do
        mkdir -p "$ICONS/${size}x${size}/apps"
        rsvg-convert -w "$size" -h "$size" "$ROOT/assets/icons/hicolor/scalable/apps/mm-guard.svg" \
            -o "$ICONS/${size}x${size}/apps/mm-guard.png"
    done
    ICON_REF="$ICONS/256x256/apps/mm-guard.png"
fi
sed -e "s|@EXEC@|$BIN|" -e "s|@ICON@|$ICON_REF|" "$ROOT/packaging/mm-guard.desktop" > "$DESKTOP"
chmod 644 "$DESKTOP"

command -v update-desktop-database >/dev/null 2>&1 &&
    update-desktop-database -q "$PREFIX/share/applications" || true
command -v gtk-update-icon-cache >/dev/null 2>&1 &&
    gtk-update-icon-cache -q -t -f "$ICONS" || true

if [ "$service" = 1 ]; then
    pkexec sh "$ROOT/tools/dev-install.sh"
    systemctl --user restart mm-guard
fi

echo "installed: $BIN"
echo "launcher:  $DESKTOP"
