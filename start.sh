#!/usr/bin/env bash
# A股监控 Web · Linux / macOS 一键启动
set -euo pipefail
cd "$(dirname "$0")"

# A 股时间口径统一按北京时间（后端缓存日期、前端轮询都以 Asia/Shanghai 为准）
export TZ="${TZ:-Asia/Shanghai}"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "未找到 python3，请先安装 Python 3.10+。"
  exit 1
fi

# Windows 拷贝过来的 .venv 不能直接复用，自动改用 .venv-linux
VENV=".venv"
if [ ! -x "$VENV/bin/python" ]; then
  if [ -x ".venv-linux/bin/python" ]; then
    VENV=".venv-linux"
  elif [ -e "$VENV" ]; then
    echo "检测到非 Linux 的 .venv，改用 .venv-linux"
    VENV=".venv-linux"
  fi
fi

if [ ! -x "$VENV/bin/python" ]; then
  echo "[1/3] 创建虚拟环境 $VENV"
  "$PYTHON_BIN" -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  "$VENV/bin/python" -m pip install -r requirements.txt
else
  echo "[1/3] 虚拟环境已存在：$VENV"
  if ! "$VENV/bin/python" -c "import fastapi, uvicorn, requests, sqlalchemy, alembic, pwdlib" >/dev/null 2>&1; then
    echo "       依赖缺失，安装 requirements.txt…"
    "$VENV/bin/python" -m pip install -r requirements.txt
  fi
fi

if [ ! -f "frontend/dist/index.html" ]; then
  echo "[2/3] 构建前端"
  if ! command -v npm >/dev/null 2>&1; then
    echo "缺少 Node.js/npm，无法构建前端；请安装 Node.js 18+，或直接复制已构建好的 frontend/dist。"
    exit 1
  fi
  ( cd frontend && npm install --no-audit --no-fund && npm run build )
else
  echo "[2/3] 前端构建已存在"
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "提示：未检测到 curl，股票搜索可能不可用（Debian/Ubuntu: sudo apt install curl）"
fi

echo "[3/4] 数据库迁移"
"$VENV/bin/python" -m alembic upgrade head

echo "[4/4] 启动 A股监控 Web：http://0.0.0.0:8000"
echo "      本机 http://127.0.0.1:8000；局域网手机使用 http://<本机IP>:8000"
exec "$VENV/bin/python" -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
