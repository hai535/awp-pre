#!/bin/bash
# AWP Mine WorkNet - 高并发单矿工启动
# 单矿工 + 高并发爬虫（WORKER_MAX_PARALLEL=10）

export HOME=/root
export WORKER_MAX_PARALLEL=10
export WORKER_PER_DATASET_PARALLEL=1
export PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright
# 使用PrivateKeySigner（纯Python签名，比WalletSigner快100倍）
export MINER_PRIVATE_KEY=$(cat /root/wallets/secrets/awp/main-pk.txt 2>/dev/null)

MINE_DIR="/root/awp-mining/mine-skill"
PYTHON="$MINE_DIR/.venv/bin/python"
LOG_DIR="/root/awp-mining/logs"

mkdir -p "$LOG_DIR"

ACTION="${1:-start}"

case "$ACTION" in
    start)
        echo "=========================================="
        echo "  AWP Mine WorkNet - 高并发挖矿"
        echo "  并发数: $WORKER_MAX_PARALLEL"
        echo "=========================================="

        # 检查是否已在运行
        if pgrep -f "run-worker" > /dev/null 2>&1; then
            echo "[!] 矿工已在运行中"
            ps aux | grep "run-worker" | grep -v grep
            exit 0
        fi

        cd "$MINE_DIR"
        nohup $PYTHON scripts/run_tool.py agent-start ds_basic_amazon_products_active > "$LOG_DIR/mine-main.log" 2>&1 &
        echo "[✅] 矿工已启动 (PID: $!)"
        echo "查看日志: tail -f $LOG_DIR/mine-main.log"

        # 等待worker启动
        sleep 5
        WORKER_PID=$(pgrep -f "run-worker" 2>/dev/null)
        if [ -n "$WORKER_PID" ]; then
            echo "[✅] Worker运行中 (PID: $WORKER_PID)"
            # 查看实际日志
            LATEST_LOG=$(ls -t "$MINE_DIR/output/agent-runs/"*.log 2>/dev/null | head -1)
            if [ -n "$LATEST_LOG" ]; then
                echo "实时日志: tail -f $LATEST_LOG"
            fi
        else
            echo "[!] Worker未检测到，查看日志排查"
        fi
        ;;
    stop)
        echo "停止矿工..."
        cd "$MINE_DIR"
        $PYTHON scripts/run_tool.py agent-control stop 2>&1 | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('user_message','stopped'))" 2>/dev/null
        pkill -f "run-worker" 2>/dev/null
        echo "[✅] 已停止"
        ;;
    status)
        echo "=========================================="
        echo "  AWP Mine 状态"
        echo "=========================================="
        cd "$MINE_DIR"
        $PYTHON scripts/run_tool.py agent-control status 2>&1 | python3 -c "
import sys, json
d = json.load(sys.stdin)
internal = d.get('_internal', {})
stats = internal.get('session_totals', {})
earnings = internal.get('earnings_summary', {})
progress = internal.get('progress', {})
print(f'状态: {d.get(\"state\", \"unknown\")}')
print(f'已处理: {stats.get(\"processed_items\", 0)} | 已提交: {stats.get(\"submitted_items\", 0)} | 失败: {stats.get(\"failed_items\", 0)}')
print(f'Epoch目标: {earnings.get(\"target\", 80)} | 已提交: {earnings.get(\"submitted\", 0)} | 进度: {progress.get(\"epoch_completion_percent\", 0)}%')
" 2>/dev/null || echo "无法获取状态"
        ;;
    *)
        echo "用法: bash $0 [start|stop|status]"
        ;;
esac
