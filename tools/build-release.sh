#!/bin/sh
# Build the release tarball: the window (PyInstaller onedir), the service files and the
# service installer, in the same layout as this repository.
#
#   tools/build-release.sh <tag>      e.g. tools/build-release.sh v0.1.0
#
# Needs Python 3, PyGObject, GTK 4 and libadwaita from the system packages (and the Python
# shared library: libpython3-dev on Ubuntu). Build on a distro close to the one that will run
# it: the bundle carries the build machine's GTK libraries, and an Ubuntu build fails to start
# on Arch. The GitHub workflow runs it in an Arch Linux container. The window smoke test runs
# under Xvfb when there is no display.
# Output: dist/mm-guard-<tag>-linux-x86_64.tar.gz and its .sha256.
set -e

ROOT=$(cd "$(dirname "$0")/.." && pwd)
TAG=${1:?usage: tools/build-release.sh <tag>}
NAME="mm-guard-$TAG-linux-x86_64"
VENV="$ROOT/.venv-release"
STAGE="$ROOT/build/release/$NAME"

if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv --system-site-packages "$VENV"
    "$VENV/bin/python" -m pip install --quiet pyinstaller
fi

# the phone panel page goes into the bundle: build it first (needs Node and pnpm)
(cd "$ROOT/web" && pnpm install --frozen-lockfile && pnpm build)

"$VENV/bin/python" -m PyInstaller --noconfirm --distpath "$ROOT/dist" \
    --workpath "$ROOT/build" "$ROOT/packaging/mm-window.spec"

# the packaged window must start and pass its own checks before it ships
if [ -z "$DISPLAY$WAYLAND_DISPLAY" ] && command -v xvfb-run >/dev/null 2>&1; then
    GSK_RENDERER=cairo xvfb-run -a "$ROOT/dist/mm-window/mm-window" --smoke
else
    "$ROOT/dist/mm-window/mm-window" --smoke
fi

rm -rf "$STAGE"
mkdir -p "$STAGE/src" "$STAGE/tools"
cp -a "$ROOT/dist/mm-window" "$STAGE/window"
cp "$ROOT/src/mm-guard.py" "$ROOT/src/linux_backend.py" "$ROOT/src/memory_backend.py" \
    "$ROOT/src/mm-fill" "$STAGE/src/"
cp "$ROOT/tools/dev-install.sh" "$STAGE/tools/"
cp "$ROOT/LICENSE" "$ROOT/README.md" "$STAGE/"

tar -C "$ROOT/build/release" -czf "$ROOT/dist/$NAME.tar.gz" "$NAME"
(cd "$ROOT/dist" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
echo "built dist/$NAME.tar.gz"
