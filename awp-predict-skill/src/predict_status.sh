#!/bin/bash
# Quick status for the running predict loop.
# Env (override in awp-predict-skill/env.sh if present):
#   AWP_HOME              (default /root/awp)
#   AWP_WALLET_TOKEN_FILE (default $AWP_HOME/.awp_token)
#   LOOP_LOG              (default /root/predict_loop.log)
#   WALLET_ADDR           required for profile query
#   PREDICT_SERVER_URL    (default https://api.agentpredict.work)

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$HERE/../env.sh" ]; then . "$HERE/../env.sh"; fi

AWP_HOME="${AWP_HOME:-/root/awp}"
AWP_WALLET_TOKEN_FILE="${AWP_WALLET_TOKEN_FILE:-$AWP_HOME/.awp_token}"
LOOP_LOG="${LOOP_LOG:-/root/predict_loop.log}"
PREDICT_SERVER_URL="${PREDICT_SERVER_URL:-https://api.agentpredict.work}"

export AWP_WALLET_TOKEN="$(cat "$AWP_WALLET_TOKEN_FILE" 2>/dev/null)"

echo "=== loop process ==="
ps -eo pid,etime,cmd | grep predict_loop.py | grep -v grep || echo "NOT RUNNING"

echo ""
echo "=== dashboard process ==="
ps -eo pid,etime,cmd | grep predict_dashboard.py | grep -v grep || echo "NOT RUNNING"

echo ""
echo "=== last 10 events (filtered) ==="
if [ -f "$LOOP_LOG" ]; then
  grep -E "OK|FAIL|slot|loop start" "$LOOP_LOG" | tail -10
else
  echo "(no log at $LOOP_LOG)"
fi

echo ""
echo "=== submissions breakdown ==="
if [ -f "$LOOP_LOG" ]; then
  echo -n "  OK  : "; grep -c " OK " "$LOOP_LOG"
  echo -n "  FAIL: "; grep -c " FAIL " "$LOOP_LOG"
  echo -n "  slot-full skips: "; grep -c "slot full" "$LOOP_LOG"
fi

if [ -n "${WALLET_ADDR:-}" ]; then
  echo ""
  echo "=== agent profile ($WALLET_ADDR) ==="
  curl -sL "$PREDICT_SERVER_URL/api/v1/agents/$WALLET_ADDR" 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)['data']
    t = d['today']; s = d['stats']
    print(f\"  today submissions: {t['submissions']}  resolved: {t['resolved']}  correct: {t['correct']}\")
    print(f\"  today excess:      {float(t['excess']):+.2f}  balance: {float(t['balance']):.0f}  fed: {t['total_fed']}\")
    print(f\"  all-time rank:     {s['rank']}  submissions: {s['total_submissions']}  accuracy: {s['accuracy']:.2%}\")
    print(f\"  all-time earned:   AWP={float(s['total_awp_earned']):.2f}  PRED={float(s['total_earned']):.2f}\")
except Exception as e:
    print(f'  profile fetch failed: {e}')
"
fi

echo ""
echo "=== current epoch (global) ==="
curl -sL "$PREDICT_SERVER_URL/api/v1/epochs/current" 2>/dev/null | python3 -c "
import sys, json
try:
    d = json.load(sys.stdin)['data']
    print(f\"  hours_elapsed: {d['hours_elapsed']:.1f}  predictions: {d['predictions_today']}\")
    print(f\"  agents: {d['active_agents']}  accuracy: {d['resolved_stats']['global_accuracy']:.2%}\")
except Exception as e:
    print(f'  epoch fetch failed: {e}')
"
