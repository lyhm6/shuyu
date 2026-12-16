#!/usr/bin/env bash
# 停止后台服务
cd "$(dirname "$0")/.."
if [ -f logs/server.pid ] && kill -0 "$(cat logs/server.pid)" 2>/dev/null; then
  PID=$(cat logs/server.pid)
  kill "$PID" 2>/dev/null || true
  sleep 1
  kill -9 "$PID" 2>/dev/null || true
  rm -f logs/server.pid
  echo "已停止（PID ${PID}）"
else
  pkill -f "uvicorn app.main:app" 2>/dev/null && echo "已停止残留进程" || echo "没有在运行的服务"
  rm -f logs/server.pid
fi
