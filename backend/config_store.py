"""自选股配置读写（JSON，线程安全，原子落盘）。"""

from __future__ import annotations

import json
import threading
from typing import Any, Dict, List

from .paths import CONFIG_PATH

_LOCK = threading.RLock()

# 默认自选：与参考项目保持一致的演示列表
DEFAULT_STOCKS: List[str] = [
    "sh000001", "sz399001", "sz001232", "sz002558", "sh603629",
    "sz000938", "sz301165", "sz000977", "sz002384", "sz002185",
    "sz002156", "sz000063", "sh603459", "sz000988", "sh601127",
    "sz000651", "sz000678", "sh603703", "sz001381", "sh603533",
    "sh601929", "sz002068", "sz000530", "sz002396", "sz002771",
    "sz002242", "sh600839", "sz002642", "sh600410", "sh600467",
    "sh600814", "sh600857", "sz002251", "sz000428", "sz000525",
    "sz000716",
]

# 管理员新建用户时的默认自选：仅一只，其余由用户自行添加
NEW_USER_STOCKS: List[str] = ["sh600519"]

_DEFAULT_CONFIG: Dict[str, Any] = {
    "model": "dev",
    "refresh_interval_ms": 2000,
    "sort": "default",
    "stock_list": DEFAULT_STOCKS,
}


def _read() -> Dict[str, Any]:
    if not CONFIG_PATH.exists():
        return dict(_DEFAULT_CONFIG)
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return dict(_DEFAULT_CONFIG)
        return data
    except Exception as e:  # noqa: BLE001
        print(f"[Config] 读取失败，使用默认配置: {e}")
        return dict(_DEFAULT_CONFIG)


def _write(data: Dict[str, Any]) -> None:
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp.replace(CONFIG_PATH)


def load_config() -> Dict[str, Any]:
    with _LOCK:
        data = _read()
        merged = dict(_DEFAULT_CONFIG)
        merged.update({k: v for k, v in data.items() if k in merged})
        if not isinstance(merged.get("stock_list"), list):
            merged["stock_list"] = list(DEFAULT_STOCKS)
        codes: List[str] = []
        for c in merged["stock_list"]:
            if isinstance(c, str) and c and c not in codes:
                codes.append(c)
        merged["stock_list"] = codes
        try:
            merged["refresh_interval_ms"] = max(
                500, int(merged.get("refresh_interval_ms") or 2000)
            )
        except (TypeError, ValueError):
            merged["refresh_interval_ms"] = 2000
        if merged.get("sort") not in ("default", "pct_desc", "volr_desc", "dist_asc"):
            merged["sort"] = "default"
        if not CONFIG_PATH.exists():
            _write(merged)
        return merged


def update_config(patch: Dict[str, Any]) -> Dict[str, Any]:
    with _LOCK:
        data = load_config()
        if "stock_list" in patch and isinstance(patch["stock_list"], list):
            codes: List[str] = []
            for c in patch["stock_list"]:
                if isinstance(c, str) and c and c not in codes:
                    codes.append(c)
            data["stock_list"] = codes
        if "refresh_interval_ms" in patch:
            try:
                data["refresh_interval_ms"] = max(
                    500, int(patch["refresh_interval_ms"])
                )
            except (TypeError, ValueError):
                pass
        if "sort" in patch and patch["sort"] in (
            "default", "pct_desc", "volr_desc", "dist_asc"
        ):
            data["sort"] = patch["sort"]
        _write(data)
        return data
