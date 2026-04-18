#!/bin/bash
# Start the predict loop and dashboard as detached (setsid) background procs.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$HERE/env.sh" ] || { echo "missing $HERE/env.sh — run install.sh first"; exit 1; }
. "$HERE/env.sh"

LOG_DIR="$(dirname "$LOOP_LOG")"
mkdir -p "$LOG_DIR"
DASH_LOG="$LOG_DIR/predict_dashboard.log"

is_up() { pgrep -f "$1" >/dev/null; }

if is_up "$HERE/src/predict_loop.py"; then
  echo "[start] loop already running (pid=$(pgrep -f "$HERE/src/predict_loop.py" | head -1))"
else
  echo "[start] launching predict_loop.py (interval=${INTERVAL}s, tickets=${LOOP_TICKETS})"
  setsid -f env \
    AWP_HOME="$AWP_HOME" \
    AWP_WALLET_TOKEN_FILE="$AWP_WALLET_TOKEN_FILE" \
    INTERVAL="$INTERVAL" \
    LOOP_TICKETS="$LOOP_TICKETS" \
    PREDICT_SERVER_URL="$PREDICT_SERVER_URL" \
    PATH="$PATH" \
    python3 "$HERE/src/predict_loop.py" >>"$LOOP_LOG" 2>&1 </dev/null
  sleep 1
fi

if is_up "$HERE/src/predict_dashboard.py"; then
  echo "[start] dashboard already running (pid=$(pgrep -f "$HERE/src/predict_dashboard.py" | head -1))"
else
  echo "[start] launching predict_dashboard.py on :$DASHBOARD_PORT"
  setsid -f env \
    DASHBOARD_PORT="$DASHBOARD_PORT" \
    DASHBOARD_HOST="$DASHBOARD_HOST" \
    LOCAL_WALLET="$LOCAL_WALLET" \
    LOOP_LOG="$LOOP_LOG" \
    UPSTREAM_URL="$PREDICT_SERVER_URL" \
    python3 "$HERE/src/predict_dashboard.py" >>"$DASH_LOG" 2>&1 </dev/null
  sleep 1
fi

"$HERE/bin/status.sh" || true
