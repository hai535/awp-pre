#!/bin/bash
# Thin wrapper — sources env.sh then delegates to src/predict_status.sh.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$HERE/env.sh" ] && . "$HERE/env.sh"
exec bash "$HERE/src/predict_status.sh"
