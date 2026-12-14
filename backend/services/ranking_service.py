"""全市场涨速榜：东财 clist（fid=f22，5 分钟涨速降序）。

主源 push2 在部分网络会 502 / 被 RST（2026-12-11、12-14 沙盒与局域网
均实测首次加载失败），自动切 push2delay 备源再试一次。
失败返回 None（与「成功但无数据」区分），调用方据此走 stale 缓存，
而不是把空列表当有效结果缓存、让页面闪「接口异常」。
"""

from __future__ import annotations

import datetime
from typing import Dict, List, Optional


from .common import UA, get_with_retry, safe_float

_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://quote.eastmoney.com/",
}

_A_SHARE_FS = "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23"
_HOSTS = ("push2.eastmoney.com", "push2delay.eastmoney.com")


class RankingService:
    @staticmethod
    def fetch_speed_rank(limit: int = 50) -> Optional[List[Dict]]:
        """成功返回行列表（可能为空）；主备源都失败返回 None。"""
        params = {
            "pn": 1, "pz": int(limit), "po": 1, "np": 1,
            "fltt": 2, "invt": 2, "fid": "f22",
            "fs": _A_SHARE_FS,
            "fields": "f2,f3,f5,f6,f12,f13,f14,f22",
            "_": str(int(datetime.datetime.now().timestamp() * 1000)),
        }
        last_err: Optional[Exception] = None
        for host in _HOSTS:
            try:
                resp = get_with_retry(
                    f"https://{host}/api/qt/clist/get",
                    params=params, headers=_HEADERS,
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
                if out:
                    return out[:limit]
                # 空结果多半是该域名被限流/异常响应，继续试备源；
                # 备源也空才按「成功但无数据」返回 []。
                last_err = RuntimeError(f"{host} 返回空 diff")
            except Exception as e:  # noqa: BLE001
                last_err = e
        if isinstance(last_err, RuntimeError) and "空 diff" in str(last_err):
            return []
        print(f"[RankingService] 涨速榜获取失败（主备源）: {last_err}")
        return None
