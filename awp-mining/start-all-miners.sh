#!/bin/bash
# AWP Mine WorkNet - 批量启动20个矿工
# 使用方法: bash start-all-miners.sh [start|stop|status]

export HOME=/root
MINE_DIR="/root/awp-mining/mine-skill"
PYTHON="$MINE_DIR/.venv/bin/python"
LOG_DIR="/root/awp-mining/logs"
PID_DIR="/root/awp-mining/pids"

# 可选：配置 LLM API Key 提高挖矿质量分
# export ANTHROPIC_API_KEY="your-key"
# export OPENAI_API_KEY="your-key"

mkdir -p "$LOG_DIR" "$PID_DIR"

start_miner() {
    local agent_id=$1
    local log_file="$LOG_DIR/agent-${agent_id}.log"
    local pid_file="$PID_DIR/agent-${agent_id}.pid"

    # 检查是否已经在运行
    if [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
        echo "[SKIP] agent-${agent_id} already running (PID: $(cat "$pid_file"))"
        return
    fi

    export AWP_AGENT_ID="agent-${agent_id}"
    export MINER_ID="mine-agent-${agent_id}"

    cd "$MINE_DIR"
    nohup $PYTHON scripts/run_tool.py agent-start ds_basic_amazon_products_active >> "$log_file" 2>&1 &
    local pid=$!
    echo "$pid" > "$pid_file"
    echo "[START] agent-${agent_id} started (PID: $pid, Log: $log_file)"

    # 延迟启动，避免同时冲击API
    sleep 3
}

stop_miner() {
    local agent_id=$1
    local pid_file="$PID_DIR/agent-${agent_id}.pid"

    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null
            echo "[STOP] agent-${agent_id} stopped (PID: $pid)"
        else
            echo "[INFO] agent-${agent_id} not running"
        fi
        rm -f "$pid_file"
    else
        echo "[INFO] agent-${agent_id} no PID file"
    fi
}

check_status() {
    local agent_id=$1
    local pid_file="$PID_DIR/agent-${agent_id}.pid"

    if [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
        echo "[RUNNING] agent-${agent_id} (PID: $(cat "$pid_file"))"
    else
        echo "[STOPPED] agent-${agent_id}"
    fi
}

ACTION="${1:-start}"

case "$ACTION" in
    start)
        echo "=========================================="
        echo "  AWP Mine WorkNet - 启动20个矿工"
        echo "=========================================="
        for i in $(seq -w 1 20); do
            start_miner "$i"
        done
        echo ""
        echo "全部矿工已启动！"
        echo "查看日志: tail -f $LOG_DIR/agent-01.log"
        echo "查看状态: bash $0 status"
        echo "停止所有: bash $0 stop"
        ;;
    stop)
        echo "=========================================="
        echo "  AWP Mine WorkNet - 停止所有矿工"
        echo "=========================================="
        for i in $(seq -w 1 20); do
            stop_miner "$i"
        done
        ;;
    status)
        echo "=========================================="
        echo "  AWP Mine WorkNet - 矿工状态"
        echo "=========================================="
        running=0
        stopped=0
        for i in $(seq -w 1 20); do
            pid_file="$PID_DIR/agent-${i}.pid"
            if [ -f "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
                running=$((running + 1))
                check_status "$i"
            else
                stopped=$((stopped + 1))
                check_status "$i"
            fi
        done
        echo ""
        echo "运行中: $running / 20"
        echo "已停止: $stopped / 20"
        ;;
    *)
        echo "用法: bash $0 [start|stop|status]"
        ;;
esac
