#!/bin/bash
# Stop the predict loop and dashboard processes.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"

kill_match() {
  local pat="$1"
  local pids
  pids="$(pgrep -f "$pat" || true)"
  if [ -n "$pids" ]; then
    echo "[stop] killing $pat ($pids)"
    # shellcheck disable=SC2086
    kill $pids || true
    sleep 1
    pids="$(pgrep -f "$pat" || true)"
    if [ -n "$pids" ]; then
      echo "[stop] force-kill $pat ($pids)"
      # shellcheck disable=SC2086
      kill -9 $pids || true
    fi
  else
    echo "[stop] no process matching $pat"
  fi
}

kill_match "$HERE/src/predict_loop.py"
kill_match "$HERE/src/predict_dashboard.py"
