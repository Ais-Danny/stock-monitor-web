"""运行配置（环境变量集中入口）。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .paths import BASE_DIR

DEFAULT_DATABASE_URL = "sqlite:///./data/stockmonitor.db"


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    database_url: str
    data_dir: Path

    cookie_name: str = "sm_session"
    cookie_secure: bool = False
    session_ttl_days: int = 7
    presence_ttl_seconds: int = 600
    transient_demand_ttl_seconds: int = 30
    quote_hub_enabled: bool = True
    auto_create_schema: bool = False
    cors_origins: tuple[str, ...] = ()
    admin_username: str = "admin"
    admin_password: str = "admin"

    quote_interval_trading: float = 2.0
    quote_interval_idle: float = 30.0
    force_zt_cooldown_seconds: int = 60

    @classmethod
    def from_env(cls) -> "Settings":
        origins = tuple(
            origin.strip()
            for origin in os.getenv("CORS_ORIGINS", "").split(",")
            if origin.strip()
        )
        return cls(
            database_url=os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL),
            data_dir=BASE_DIR / "data",
            cookie_name=os.getenv("COOKIE_NAME", "sm_session"),
            cookie_secure=_env_bool("COOKIE_SECURE", False),
            session_ttl_days=_env_int("SESSION_TTL_DAYS", 7),
            presence_ttl_seconds=_env_int("PRESENCE_TTL_SECONDS", 600),
            transient_demand_ttl_seconds=_env_int("TRANSIENT_DEMAND_TTL_SECONDS", 30),
            quote_hub_enabled=_env_bool("QUOTE_HUB_ENABLED", True),
            auto_create_schema=_env_bool("AUTO_CREATE_SCHEMA", False),
            cors_origins=origins,
            admin_username=os.getenv("INIT_ADMIN_USERNAME", "admin"),
            admin_password=os.getenv("INIT_ADMIN_PASSWORD", "admin"),
            quote_interval_trading=float(os.getenv("QUOTE_INTERVAL_TRADING", "2")),
            quote_interval_idle=float(os.getenv("QUOTE_INTERVAL_IDLE", "30")),
            force_zt_cooldown_seconds=_env_int("FORCE_ZT_COOLDOWN_SECONDS", 60),
        )
