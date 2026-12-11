#!/bin/sh
set -eu

# 绑定挂载的目录可能由 Docker 以 root 创建；先修正权限，再降权运行应用
if [ "$(id -u)" = "0" ]; then
    mkdir -p /app/data /app/cache /app/export
    chown -R app:app /app/data /app/cache /app/export
    exec gosu app "$0" "$@"
fi

# 单 worker：Quote Hub 与 TTL 缓存均在进程内，多 worker 会重复请求上游
python -m alembic upgrade head
exec "$@"
