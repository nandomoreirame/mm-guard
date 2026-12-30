#!/bin/sh
# Install the mm-guard service files for development. Run as root, e.g.
# pkexec sh "$PWD/tools/dev-install.sh". Copies only the three service
# files; it never touches the python3 interpreter or any capability.
set -e
DIR=/usr/local/lib/mm-guard
SRC="$(dirname "$0")/../src"
mkdir -p "$DIR"
install -m 644 "$SRC/mm-guard.py" "$SRC/linux_backend.py" "$SRC/memory_backend.py" "$DIR/"
