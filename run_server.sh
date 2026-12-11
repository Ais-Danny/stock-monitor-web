#!/usr/bin/env bash
# 仅启动 A股监控 Web 服务（已执行过 start.sh）
set -euo pipefail
cd "$(dirname "$0")"
export TZ="${TZ:-Asia/Shanghai}"

VENV=".venv"
if [ ! -x "$VENV/bin/python" ]; then
  VENV=".venv-linux"
fi
if [ ! -x "$VENV/bin/python" ]; then
  echo "未找到 Linux 虚拟环境，请先运行：bash start.sh"
  exit 1
fi

"$VENV/bin/python" -m alembic upgrade head
exec "$VENV/bin/python" -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
