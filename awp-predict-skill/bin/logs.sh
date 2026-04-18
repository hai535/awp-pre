#!/bin/bash
# Tail the loop log (or dashboard log with --dash).
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$HERE/env.sh" ] && . "$HERE/env.sh"

TARGET="$LOOP_LOG"
if [ "${1:-}" = "--dash" ] || [ "${1:-}" = "-d" ]; then
  TARGET="$(dirname "$LOOP_LOG")/predict_dashboard.log"
fi

[ -f "$TARGET" ] || { echo "no log at $TARGET"; exit 1; }
exec tail -n 50 -f "$TARGET"
