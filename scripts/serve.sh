#!/usr/bin/env bash
# ============================================================
#  后台常驻启动（关掉终端也不会退出）
#  用法： bash scripts/serve.sh [端口]     默认 8848
#         bash scripts/stop.sh             停止
#         bash scripts/status.sh           查看状态
# ============================================================
set -e
cd "$(dirname "$0")/.."

PORT="${1:-8848}"
PY="../.venv/bin/python"
mkdir -p logs

if [ ! -x "$PY" ]; then
  echo "未找到虚拟环境，正在创建 ..."
  python3 -m venv ../.venv
  ../.venv/bin/pip install -q -U pip
  ../.venv/bin/pip install -q -r requirements.txt
fi

if [ ! -f ".env" ]; then
  echo "缺少 .env：已生成模板，请填入大模型 API Key 后重试。"
  printf 'SHUYU_LLM_BASE_URL=https://api.deepseek.com/v1\nSHUYU_LLM_MODEL=deepseek-chat\nSHUYU_LLM_API_KEY=\n' > .env
  exit 1
fi

if [ -f logs/server.pid ] && kill -0 "$(cat logs/server.pid)" 2>/dev/null; then
  echo "已在运行（PID $(cat logs/server.pid)）→ http://127.0.0.1:${PORT}"
  exit 0
fi

# 端口占用检查
if lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "端口 ${PORT} 已被占用，换一个：bash scripts/serve.sh 8899"
  exit 1
fi

# macOS 的 Python 默认用自带的 certifi，某些网络环境（企业代理 / 系统 CA）会被拒绝；
# 优先使用系统信任库，避免大模型调用报 SSL: CERTIFICATE_VERIFY_FAILED
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/ssl/cert.pem}"

nohup "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "${PORT}" \
  > logs/server.log 2>&1 &
echo $! > logs/server.pid
disown 2>/dev/null || true

for i in $(seq 1 40); do
  if curl -s -m 1 -o /dev/null "http://127.0.0.1:${PORT}/api/health"; then
    echo ""
    echo "  数语已启动  →  http://127.0.0.1:${PORT}"
    echo "  PID $(cat logs/server.pid) · 日志 logs/server.log"
    echo "  停止：bash scripts/stop.sh"
    echo ""
    [ "${SHUYU_OPEN:-0}" = "1" ] && command -v open >/dev/null && open "http://127.0.0.1:${PORT}" || true
    exit 0
  fi
  sleep 0.4
done

echo "启动超时，请查看 logs/server.log："
tail -20 logs/server.log
exit 1
