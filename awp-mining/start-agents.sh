#!/bin/bash
# AWP Mine WorkNet - 多代理矿工启动器
# 每个代理使用独立的钱包和工作目录

export HOME=/root
export WORKER_MAX_PARALLEL=3
export WORKER_PER_DATASET_PARALLEL=1
export PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright

MINE_DIR="/root/awp-mining/mine-skill"
PYTHON="$MINE_DIR/.venv/bin/python"
LOG_DIR="/root/awp-mining/logs"
PID_DIR="/root/awp-mining/pids"
WALLET_DIR="/root/wallets/secrets/awp"

mkdir -p "$LOG_DIR" "$PID_DIR"

ACTION="${1:-start}"
# 要启动的代理编号列表
AGENTS="${2:-01 02 03}"

get_pk() {
    python3 -c "import json; d=json.load(open('$WALLET_DIR/agent-${1}.json')); print(d.get('privateKey', d.get('private_key','')))"
}

get_addr() {
    python3 -c "import json; d=json.load(open('$WALLET_DIR/agent-${1}.json')); print(d.get('address',''))"
}

case "$ACTION" in
    start)
        echo "=========================================="
        echo "  AWP Multi-Agent Mine WorkNet"
        echo "  启动代理: $AGENTS"
        echo "=========================================="

        for agent_id in $AGENTS; do
            ADDR=$(get_addr $agent_id)
            PK=$(get_pk $agent_id)
            PID_FILE="$PID_DIR/agent-${agent_id}.pid"

            # 检查是否已在运行
            if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
                echo "[!] agent-${agent_id} (${ADDR}) 已在运行 (PID: $(cat $PID_FILE))"
                continue
            fi

            echo "[*] 启动 agent-${agent_id} (${ADDR})..."

            # 用 MINER_PRIVATE_KEY 指定钱包（PrivateKeySigner，纯Python签名）
            cd "$MINE_DIR"
            MINER_PRIVATE_KEY="$PK" \
            MINE_AGENT_ID="agent-${agent_id}" \
            nohup $PYTHON -u scripts/run_tool.py run-worker 60 0 \
                > "$LOG_DIR/mine-agent-${agent_id}.log" 2>&1 &

            WORKER_PID=$!
            echo $WORKER_PID > "$PID_FILE"
            echo "[✅] agent-${agent_id} 已启动 (PID: $WORKER_PID)"
            echo "    日志: tail -f $LOG_DIR/mine-agent-${agent_id}.log"

            # 间隔5秒启动下一个，避免同时抢资源
            sleep 5
        done

        echo ""
        echo "=========================================="
        echo "  全部代理已启动！"
        echo "  查看状态: bash $0 status"
        echo "=========================================="
        ;;

    stop)
        echo "停止所有代理矿工..."
        for agent_id in $AGENTS; do
            PID_FILE="$PID_DIR/agent-${agent_id}.pid"
            if [ -f "$PID_FILE" ]; then
                PID=$(cat "$PID_FILE")
                if kill -0 $PID 2>/dev/null; then
                    kill $PID 2>/dev/null
                    echo "[✅] agent-${agent_id} 已停止 (PID: $PID)"
                else
                    echo "[!] agent-${agent_id} 已不存在"
                fi
                rm -f "$PID_FILE"
            fi
        done
        # 清理残留
        pkill -f "MINE_AGENT_ID=agent-" 2>/dev/null
        echo "全部已停止"
        ;;

    status)
        echo "=========================================="
        echo "  AWP Multi-Agent 状态"
        echo "=========================================="
        printf "%-12s %-44s %-8s %-10s\n" "代理" "地址" "PID" "状态"
        echo "--------------------------------------------------------------------"
        for agent_id in $AGENTS; do
            ADDR=$(get_addr $agent_id)
            PID_FILE="$PID_DIR/agent-${agent_id}.pid"
            if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
                PID=$(cat "$PID_FILE")
                MEM=$(ps -o rss= -p $PID 2>/dev/null | awk '{printf "%.0fMB", $1/1024}')
                printf "%-12s %-44s %-8s %-10s\n" "agent-${agent_id}" "$ADDR" "$PID" "🟢 ${MEM}"
            else
                printf "%-12s %-44s %-8s %-10s\n" "agent-${agent_id}" "$ADDR" "-" "🔴 停止"
            fi
        done
        echo ""
        echo "内存使用:"
        free -h | head -2
        ;;

    logs)
        # 查看所有代理日志的最后几行
        for agent_id in $AGENTS; do
            echo "=== agent-${agent_id} 最新日志 ==="
            tail -5 "$LOG_DIR/mine-agent-${agent_id}.log" 2>/dev/null || echo "无日志"
            echo ""
        done
        ;;

    *)
        echo "用法: bash $0 [start|stop|status|logs] [代理编号列表]"
        echo "示例: bash $0 start '01 02 03'"
        echo "      bash $0 status '01 02 03 04 05'"
        ;;
esac
