#!/bin/bash
# AWP Predict - 最终版循环脚本（调用Python处理）
export HOME=/root
LOG_FILE="/root/awp-mining/logs/predict-loop.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

> "$LOG_FILE"
log "========== Predict Final Loop Started =========="

while true; do
    export AWP_WALLET_TOKEN=$(awp-wallet unlock --duration 86400 --scope full --raw 2>/dev/null)

    result=$(python3 /root/awp-mining/predict_submit.py 2>&1)
    log "$result"

    log "💤 Sleeping 90s..."
    sleep 90
done
