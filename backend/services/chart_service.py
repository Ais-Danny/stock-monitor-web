"""分时数据服务：腾讯 proxy 主源 + 东财 trends2 备源。"""

from __future__ import annotations

import json
import re
from typing import List

import requests

from .common import UA
from .kline_service import KlineService

_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://finance.qq.com/",
}
_EM_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://quote.eastmoney.com/",
}


class ChartService:
    @staticmethod
    def fetch_minute_data(code: str) -> List[dict]:
        data = ChartService._fetch_tencent(code)
        if data:
            return data
        return ChartService._fetch_eastmoney(code)

    @staticmethod
    def _fetch_tencent(code: str) -> List[dict]:
        tcode = ChartService._tencent_code(code)
        url = (
            "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/minute/query"
            f"?code={tcode}&_var=min_data_{tcode}"
        )
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=5)
            m = re.search(r"min_data_\w+=(.*)", resp.text)
            if not m:
                return []
            raw = json.loads(m.group(1))
            data_node = (raw.get("data") or {}).get(tcode, {})
            entries = (data_node.get("data") or {}).get("data", [])
            if not entries:
                entries = data_node.get("data", [])
            if not isinstance(entries, list) or not entries:
                return []
            result: List[dict] = []
            prev_vol = 0
            for entry in entries:
                parts = str(entry).split()
                if len(parts) < 3:
                    continue
                t = parts[0]
                price = float(parts[1])
                cum_vol = int(float(parts[2]))
                result.append({
                    "time": f"{t[:2]}:{t[2:]}",
                    "price": price,
                    "volume": max(0, cum_vol - prev_vol),
                })
                prev_vol = cum_vol
            return result
        except Exception as e:  # noqa: BLE001
            print(f"[ChartService] 腾讯分时源失败: {e}")
            return []

    @staticmethod
    def _tencent_code(code: str) -> str:
        if code.startswith(("sh", "sz")):
            return code.lower()
        if code.startswith(("6", "9")):
            return f"sh{code}"
        return f"sz{code}"

    @staticmethod
    def _fetch_eastmoney(code: str) -> List[dict]:
        params = {
            "secid": KlineService._eastmoney_secid(code),
            "fields1": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13",
            "fields2": "f51,f52,f53,f54,f55,f56",
            "ndays": 1,
            "iscr": 0,
        }
        try:
            resp = requests.get(
                "https://push2his.eastmoney.com/api/qt/stock/trends2/get",
                params=params, headers=_EM_HEADERS, timeout=5,
            )
            node = resp.json().get("data") or {}
            result: List[dict] = []
            for row in node.get("trends") or []:
                parts = row.split(",")
                if len(parts) < 6:
                    continue
                result.append({
                    "time": parts[0][11:16],
                    "price": float(parts[2]),
                    "volume": int(float(parts[5])),
                })
            return result
        except Exception as e:  # noqa: BLE001
            print(f"[ChartService] 东财分时源失败: {e}")
            return []
