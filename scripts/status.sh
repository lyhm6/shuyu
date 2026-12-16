#!/usr/bin/env bash
cd "$(dirname "$0")/.."
PORT="${1:-8848}"
if curl -s -m 2 "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1; then
  echo "● 运行中 → http://127.0.0.1:${PORT}"
  curl -s "http://127.0.0.1:${PORT}/api/health" | head -c 220; echo
else
  echo "○ 未运行（启动：bash scripts/serve.sh）"
fi
