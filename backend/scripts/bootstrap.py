"""首次初始化：创建 admin/admin 并导入旧 config.json 自选。"""

from __future__ import annotations

import json
from typing import List, Optional

from ..auth.security import hash_password
from ..config_store import DEFAULT_STOCKS
from ..db import repositories
from ..db.base import Database
from ..paths import CONFIG_PATH
from ..settings import Settings
from ..validation import normalize_codes


def _legacy_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def seed_database(db: Database, settings: Settings) -> bool:
    """幂等 seed；返回是否创建了初始管理员。"""
    with db.session() as session:
        if repositories.count_users(session) > 0:
            return False

        legacy = _legacy_config()
        codes: List[str] = normalize_codes(legacy.get("stock_list"))
        if not codes:
            codes = list(DEFAULT_STOCKS)
        try:
            refresh = max(500, int(legacy.get("refresh_interval_ms") or 2000))
        except (TypeError, ValueError):
            refresh = 2000
        sort = legacy.get("sort")
        if sort not in repositories.VALID_SORTS:
            sort = "default"

        repositories.create_user(
            session,
            username=settings.admin_username,
            password_hash=hash_password(settings.admin_password),
            display_name="管理员",
            is_admin=True,
            must_change_password=True,
            watchlist=codes,
            refresh_interval_ms=refresh,
            sort=sort,
        )
        print(
            f"[Bootstrap] 已创建初始管理员 {settings.admin_username}，"
            "首次登录必须修改密码；已导入自选数量："
            f"{len(codes)}"
        )
        return True


def main() -> None:
    settings = Settings.from_env()
    db = Database(settings.database_url, settings.data_dir)
    if not db.has_table("users"):
        print("数据库尚未初始化，请先执行：alembic upgrade head")
        raise SystemExit(1)
    created = seed_database(db, settings)
    if not created:
        print("已存在用户，无需初始化")


if __name__ == "__main__":
    main()
