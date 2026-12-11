"""北京时间与 A 股交易时段判断（后端缓存 TTL / Quote Hub 使用）。"""

from __future__ import annotations

import datetime

try:
    from zoneinfo import ZoneInfo

    CN_TZ = ZoneInfo("Asia/Shanghai")
except Exception:  # noqa: BLE001
    # 中国无夏令时；Windows 缺少 IANA tzdata 时固定 UTC+8
    CN_TZ = datetime.timezone(datetime.timedelta(hours=8))


def now_cn() -> datetime.datetime:
    return datetime.datetime.now(CN_TZ)


def now_utc() -> datetime.datetime:
    """数据库统一存 naive UTC，便于 SQLite/MySQL 迁移。"""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def is_trading_time(date: datetime.datetime | None = None) -> bool:
    now = date or now_cn()
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return (
        9 * 60 + 15 <= minutes <= 11 * 60 + 30
        or 13 * 60 <= minutes <= 15 * 60
    )


def trading_ttl(trading_seconds: float, idle_seconds: float) -> float:
    return trading_seconds if is_trading_time() else idle_seconds
