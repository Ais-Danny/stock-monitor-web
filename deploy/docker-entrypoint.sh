#!/bin/sh
set -eu

# 绑定挂载的目录可能由 Docker 以 root 创建；先修正权限，再降权运行应用
if [ "$(id -u)" = "0" ]; then
    mkdir -p /app/data /app/cache /app/export
    chown -R app:app /app/data /app/cache /app/export
    exec gosu app "$0" "$@"
fi

# MySQL 刚 healthy 时可能尚未完全可连接，Alembic 失败时重试
attempt=0
until python -m alembic upgrade head; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ]; then
        echo "Alembic 迁移失败，已重试 ${attempt} 次" >&2
        exit 1
    fi
    echo "等待数据库就绪（${attempt}/30）…" >&2
    sleep 2
done

# 单 worker：Quote Hub 与 TTL 缓存均在进程内，多 worker 会重复请求上游
exec "$@"
