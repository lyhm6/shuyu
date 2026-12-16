#!/bin/sh
# 启动入口：把内置数据集同步到数据目录（挂载卷为空时也能看到示例数据），再启动服务
set -e
DATA_DIR="${SHUYU_DATASETS_DIR:-/app/datasets}"
mkdir -p "$DATA_DIR"

if [ -d /app/datasets-default ]; then
  for d in /app/datasets-default/*; do
    [ -e "$d" ] || continue
    name=$(basename "$d")
    if [ ! -e "$DATA_DIR/$name" ]; then
      cp -R "$d" "$DATA_DIR/$name"
    fi
  done
fi

exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-${SHUYU_PORT:-8848}}"
