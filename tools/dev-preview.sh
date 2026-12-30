#!/bin/sh
# Start the window from the source tree for development: no build, no install.
#
#   tools/dev-preview.sh                   the real service and game, like the installed window
#   tools/dev-preview.sh --page map        open on a page: resources, modes, map, logs, about, service
#   tools/dev-preview.sh --fake            fake service, so no game is needed
#   tools/dev-preview.sh --fake --state stopped   fake state: active, closed, stopped or outdated
#
# The preview never joins an installed window: both can run at the same time.
set -e

ROOT=$(cd "$(dirname "$0")/.." && pwd)
fake=0
page=""
state=""

while [ $# -gt 0 ]; do
    case "$1" in
        --fake) fake=1 ;;
        --live) ;;  # kept for old habits: live is the default
        --page) page=${2:?--page needs a page name}; shift ;;
        --state) state=${2:?--state needs a state}; shift ;;
        -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

if [ "$fake" = 1 ]; then
    export MM_WINDOW_FAKE=1
    [ -n "$state" ] && export MM_WINDOW_FAKE_STATE="$state"
elif [ -n "$state" ]; then
    echo "--state needs --fake" >&2
    exit 2
fi
[ -n "$page" ] && export MM_WINDOW_PAGE="$page"
export MM_WINDOW_DEV=1

exec /usr/bin/python3 "$ROOT/src/mm-window.py"
