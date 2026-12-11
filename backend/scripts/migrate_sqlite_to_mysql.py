"""把旧 SQLite 的用户/自选/偏好/会话迁移到 MySQL。

用法（Docker）：
    docker compose run --rm app \
      python -m backend.scripts.migrate_sqlite_to_mysql \
      --source /app/data/legacy.db

目标库默认读取 DATABASE_URL；要求先执行 `alembic upgrade head`。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, Sequence

from sqlalchemy import MetaData, Table, create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine

from ..db.models import Base

# 外键顺序：users 必须最先，auth_sessions 最后
TABLE_ORDER: Sequence[str] = (
    "users",
    "user_preferences",
    "watchlist_items",
    "auth_sessions",
)
DELETE_ORDER: Sequence[str] = (
    "auth_sessions",
    "watchlist_items",
    "user_preferences",
    "users",
)
AUTO_INCREMENT_TABLES: Sequence[str] = (
    "users",
    "watchlist_items",
    "auth_sessions",
)


def _source_url(source: str) -> str:
    source = str(source)
    if source.startswith("sqlite:") or "://" in source:
        return source
    path = Path(source).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"SQLite 文件不存在：{path}")
    return f"sqlite:///{path.as_posix()}"


def _chunks(rows: list[dict], size: int) -> Iterable[list[dict]]:
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


def _count(conn, table: Table) -> int:
    return int(conn.scalar(select(func.count()).select_from(table)) or 0)


def migrate(
    source: str,
    target: str,
    *,
    replace: bool = False,
    skip_sessions: bool = False,
    batch_size: int = 500,
) -> Dict[str, int]:
    """执行迁移，返回目标表行数；失败时抛出异常。"""
    if not target:
        raise ValueError("缺少目标 DATABASE_URL")
    if batch_size < 1:
        raise ValueError("batch_size 必须大于 0")

    source_engine = create_engine(_source_url(source), pool_pre_ping=True)
    target_engine = create_engine(target, pool_pre_ping=True, pool_recycle=3600)
    try:
        source_meta = MetaData()
        source_tables = {
            name: Table(name, source_meta, autoload_with=source_engine)
            for name in TABLE_ORDER
        }
        target_tables = {name: Base.metadata.tables[name] for name in TABLE_ORDER}

        with target_engine.connect() as conn:
            inspector = inspect(conn)
            missing = [
                name for name in TABLE_ORDER if not inspector.has_table(name)
            ]
        if missing:
            raise RuntimeError(
                "目标库尚未初始化，请先执行 alembic upgrade head（缺表："
                + ", ".join(missing)
                + "）"
            )

        with target_engine.connect() as conn:
            existing = _count(conn, target_tables["users"])
        if existing and not replace:
            raise RuntimeError(
                f"目标库已有 {existing} 个用户，拒绝覆盖；确认后加 --replace"
            )

        summary: Dict[str, int] = {}
        with source_engine.connect() as sconn, target_engine.begin() as tconn:
            if replace:
                for name in DELETE_ORDER:
                    tconn.execute(target_tables[name].delete())

            for name in TABLE_ORDER:
                if skip_sessions and name == "auth_sessions":
                    summary[name] = 0
                    continue
                source_table = source_tables[name]
                target_table = target_tables[name]
                columns = {col.name for col in target_table.columns}
                rows = [
                    {key: value for key, value in row.items() if key in columns}
                    for row in sconn.execute(select(source_table)).mappings()
                ]
                for batch in _chunks(rows, batch_size):
                    tconn.execute(target_table.insert(), batch)
                summary[name] = len(rows)

        if target_engine.dialect.name in ("mysql", "mariadb"):
            with target_engine.begin() as tconn:
                for name in AUTO_INCREMENT_TABLES:
                    table = target_tables[name]
                    max_id = tconn.scalar(select(func.max(table.c.id)))
                    if max_id is not None:
                        tconn.execute(
                            text(
                                f"ALTER TABLE `{name}` AUTO_INCREMENT = "
                                f"{int(max_id) + 1}"
                            )
                        )

        with target_engine.connect() as conn:
            for name in TABLE_ORDER:
                if skip_sessions and name == "auth_sessions":
                    continue
                summary[name] = _count(conn, target_tables[name])
        return summary
    finally:
        source_engine.dispose()
        target_engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="把旧 SQLite 数据迁移到 MySQL（保留 ID、密码哈希与会话）"
    )
    parser.add_argument(
        "--source",
        required=True,
        help="旧 SQLite 文件路径，例如 /app/data/legacy.db",
    )
    parser.add_argument(
        "--target",
        default=os.getenv("DATABASE_URL", ""),
        help="目标 SQLAlchemy URL；默认读取 DATABASE_URL",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="目标已有用户时先清空 4 张业务表再导入",
    )
    parser.add_argument(
        "--skip-sessions",
        action="store_true",
        help="不迁移 auth_sessions，切换后所有用户需重新登录",
    )
    args = parser.parse_args()

    try:
        summary = migrate(
            args.source,
            args.target,
            replace=args.replace,
            skip_sessions=args.skip_sessions,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[migrate] 失败：{exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print("[migrate] 完成，目标库行数：")
    for name in TABLE_ORDER:
        if args.skip_sessions and name == "auth_sessions":
            print(f"  {name}: skipped")
        else:
            print(f"  {name}: {summary.get(name, 0)}")


if __name__ == "__main__":
    main()
