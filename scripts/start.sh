#!/usr/bin/env bash
# ============================================================
#  「数语」一键启动脚本
#  用法： bash scripts/start.sh  [端口]
# ============================================================
set -e
cd "$(dirname "$0")/.."

PORT="${1:-8848}"
PY="../.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "未找到虚拟环境，正在创建 .venv ..."
  python3 -m venv ../.venv
  ../.venv/bin/pip install -q -U pip
  ../.venv/bin/pip install -q -r requirements.txt
fi

if [ ! -f "shuyu.duckdb" ]; then
  echo "未找到数据库，正在生成数据集（约 1 分钟）..."
  "$PY" data/build_dataset.py
  "$PY" data/build_db.py
fi

if [ ! -f ".env" ]; then
  echo "缺少 .env，已生成模板，请填入大模型 API Key 后重新运行。"
  printf 'SHUYU_LLM_BASE_URL=https://api.deepseek.com/v1\nSHUYU_LLM_MODEL=deepseek-chat\nSHUYU_LLM_API_KEY=\n' > .env
  exit 1
fi

echo ""
echo "  ┌────────────────────────────────────────────┐"
echo "  │  数语 ShuYu · 自然语言数据分析智能体        │"
echo "  │  http://127.0.0.1:${PORT}                   │"
echo "  └────────────────────────────────────────────┘"
echo ""

sleep 1
( sleep 1.5; [ "${SHUYU_OPEN:-0}" = "1" ] && (command -v open >/dev/null && open "http://127.0.0.1:${PORT}") || true ) &

exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
