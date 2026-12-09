"""全市场涨速榜：东财 clist（fid=f22，5 分钟涨速降序）。"""

from __future__ import annotations

import datetime
from typing import Dict, List

import requests

from .common import UA, safe_float

_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://quote.eastmoney.com/",
}

_A_SHARE_FS = "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23"


class RankingService:
    @staticmethod
    def fetch_speed_rank(limit: int = 50) -> List[Dict]:
        params = {
            "pn": 1, "pz": int(limit), "po": 1, "np": 1,
            "fltt": 2, "invt": 2, "fid": "f22",
            "fs": _A_SHARE_FS,
            "fields": "f2,f3,f5,f6,f12,f13,f14,f22",
            "_": str(int(datetime.datetime.now().timestamp() * 1000)),
        }
        try:
            resp = requests.get(
                "https://push2.eastmoney.com/api/qt/clist/get",
                params=params, headers=_HEADERS, timeout=6,
            )
            data = (resp.json() or {}).get("data") or {}
            diff = data.get("diff") or []
            if isinstance(diff, dict):
                diff = list(diff.values())
            out: List[Dict] = []
            for it in diff:
                code = str(it.get("f12", "")).strip()
                price = safe_float(it.get("f2"))
                if not code or price <= 0:
                    continue
                prefix = "sh" if str(it.get("f13")) == "1" else "sz"
                out.append({
                    "code": prefix + code,
                    "plain_code": code,
                    "name": str(it.get("f14", "")).strip(),
                    "price": price,
                    "pct": safe_float(it.get("f3")),
                    "speed": safe_float(it.get("f22")),
                    "volume": safe_float(it.get("f5")),
                    "amount": safe_float(it.get("f6")),
                })
            return out[:limit]
        except Exception as e:  # noqa: BLE001
            print(f"[RankingService] 涨速榜获取失败: {e}")
            return []
