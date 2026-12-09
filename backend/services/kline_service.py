"""K 线服务：新浪主源（日K/5分）+ 东方财富主备源（1分）。"""

from __future__ import annotations

from typing import List

import requests

from .common import UA

_PERIOD_TO_KLT = {"day": "101", "min5": "5", "min1": "1"}
_PERIOD_TO_SINA_SCALE = {"day": "240", "min5": "5"}

_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://quote.eastmoney.com/",
}


class KlineService:
    @staticmethod
    def fetch_kline(code: str, period: str, datalen: int = 240) -> List[dict]:
        if period in _PERIOD_TO_SINA_SCALE:
            bars = KlineService._fetch_sina(code, period, datalen)
            if bars:
                return bars[-datalen:]
        bars = KlineService._fetch_eastmoney(code, period, datalen)
        if bars:
            return bars[-datalen:]
        if period == "min1":
            bars = KlineService._fetch_eastmoney(code, period, datalen, use_push2=True)
            if bars:
                return bars[-datalen:]
        return []

    @staticmethod
    def _eastmoney_secid(code: str) -> str:
        if code.startswith("sh"):
            return f"1.{code[2:]}"
        if code.startswith("sz"):
            return f"0.{code[2:]}"
        if code.startswith("bj"):
            return f"0.{code[2:]}"
        return f"1.{code}" if code.startswith(("5", "6", "9")) else f"0.{code}"

    @staticmethod
    def _sina_symbol(code: str) -> str:
        if code.startswith(("sh", "sz")):
            return code
        return ("sh" + code) if code.startswith(("5", "6", "9")) else ("sz" + code)

    @staticmethod
    def _normalize_time(raw: str, period: str) -> str:
        raw = raw.strip()
        if period == "day":
            return raw[:10] if len(raw) >= 10 else raw
        if " " in raw:
            date_part, time_part = raw.split(" ", 1)
            return f"{date_part} {time_part[:5]}"
        return raw

    @staticmethod
    def _fetch_eastmoney(
        code: str, period: str, datalen: int, use_push2: bool = False
    ) -> List[dict]:
        klt = _PERIOD_TO_KLT.get(period)
        if not klt:
            return []
        secid = KlineService._eastmoney_secid(code)
        host = "push2.eastmoney.com" if use_push2 else "push2his.eastmoney.com"
        url = (
            f"http://{host}/api/qt/stock/kline/get"
            f"?secid={secid}&klt={klt}&fqt=0&end=20500101&lmt={datalen}"
            "&fields1=f1,f2,f3,f4,f5,f6"
            "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
        )
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=5)
            raw = resp.json()
            klines = (raw.get("data") or {}).get("klines") or []
            result: List[dict] = []
            for line in klines:
                parts = line.split(",")
                if len(parts) < 6:
                    continue
                result.append({
                    "time": KlineService._normalize_time(parts[0], period),
                    "open": float(parts[1]),
                    "close": float(parts[2]),
                    "high": float(parts[3]),
                    "low": float(parts[4]),
                    "volume": float(parts[5]),
                })
            return result
        except Exception as e:  # noqa: BLE001
            print(f"[KlineService] 东方财富 K 线失败 ({host}): {e}")
            return []

    @staticmethod
    def _fetch_sina(code: str, period: str, datalen: int) -> List[dict]:
        scale = _PERIOD_TO_SINA_SCALE.get(period)
        if not scale:
            return []
        symbol = KlineService._sina_symbol(code)
        url = (
            "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php"
            "/CN_MarketData.getKLineData"
            f"?symbol={symbol}&scale={scale}&ma=no&datalen={datalen}"
        )
        headers = {
            "User-Agent": UA,
            "Referer": "https://finance.sina.com.cn/",
        }
        try:
            resp = requests.get(url, headers=headers, timeout=5)
            data = resp.json()
            if not data:
                return []
            result: List[dict] = []
            for item in data:
                day = str(item.get("day", ""))
                vol = float(item.get("volume", 0) or 0)
                result.append({
                    "time": KlineService._normalize_time(day, period),
                    "open": float(item.get("open", 0) or 0),
                    "high": float(item.get("high", 0) or 0),
                    "close": float(item.get("close", 0) or 0),
                    "low": float(item.get("low", 0) or 0),
                    "volume": vol / 100 if vol > 0 else 0,  # 股 → 手
                })
            return result
        except Exception as e:  # noqa: BLE001
            print(f"[KlineService] 新浪 K 线失败: {e}")
            return []
