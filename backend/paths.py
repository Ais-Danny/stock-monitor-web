"""项目路径常量。"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "cache"
CONFIG_PATH = BASE_DIR / "config.json"
EXPORT_DIR = BASE_DIR / "export"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


def ensure_dirs() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
