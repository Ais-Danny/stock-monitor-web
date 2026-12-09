"""腾讯行情服务：一次 HTTP 请求取回多只股票的完整行情与五档盘口。

腾讯 qt.gtimg.cn 响应字段（以 "~" 分隔）：
  [1]名称 [2]代码 [3]现价 [4]昨收 [5]今开 [6]成交量(手)
  [9,11,13,15,17]买1-5价  [10,12,14,16,18]买量(手)
  [19,21,23,25,27]卖1-5价 [20,22,24,26,28]卖量(手)
  [30]行情时间 [31]涨跌 [32]涨跌% [33]最高 [34]最低
  [36]成交量(手) [37]成交额(万) [38]换手率 [39]PE
  [43]振幅 [44]流通市值 [45]总市值 [46]PB
  [47]涨停价 [48]跌停价 [49]量比 [51]均价

⚠ 响应变量名 v_sh000001 才是可靠的市场标识：上证指数 sh000001 与
  平安银行 sz000001 的 fields[2] 都是 000001。
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

import requests

from .common import UA, plain_code, safe_float, to_prefixed

_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://finance.qq.com/",
}

_QUOTE_URL = "http://qt.gtimg.cn/q="


def _parse_tencent(text: str) -> Dict[str, dict]:
    result: Dict[str, dict] = {}
    for segment in text.split(";"):
        segment = segment.strip()
        if not segment:
            continue
        m = re.search(r'"(.*)"', segment)
        if not m:
            continue
        fields = m.group(1).split("~")
        if len(fields) < 50:
            continue
        stock_code = fields[2]
        m_var = re.match(r"v_([a-z]{2}\d{6})\s*=", segment)
        prefixed = m_var.group(1) if m_var else to_prefixed(stock_code)

        def f(i: int) -> float:
            return safe_float(fields[i]) if i < len(fields) else 0.0

        def lots(i: int) -> float:
            """手 → 股"""
            return f(i) * 100.0

        bids = []
        asks = []
        for i, base in enumerate((9, 11, 13, 15, 17), start=1):
            price = f(base)
            volume = lots(base + 1)
            bids.append((price, volume))
        for i, base in enumerate((19, 21, 23, 25, 27), start=1):
            price = f(base)
            volume = lots(base + 1)
            asks.append((price, volume))

        now = f(3)
        limit_up = f(47)
        limit_down = f(48)
        bid1 = f(9)
        bid1_volume = lots(10)
        is_limit_up = limit_up > 0 and abs(now - limit_up) < 0.001
        is_limit_down = limit_down > 0 and abs(now - limit_down) < 0.001
        amount = f(37) * 10000.0
        pct_to_limit_up = (
            max(0.0, (limit_up - now) / now * 100.0)
            if limit_up > 0 and now > 0
            else 0.0
        )

        result[prefixed] = {
            "prefixed": prefixed,
            "code": stock_code,
            "name": fields[1].strip(),
            "now": now,
            "prev_close": f(4),
            "open": f(5),
            "high": f(33),
            "low": f(34),
            "change": f(31),
            "change_percent": f(32),
            "volume": lots(6),
            "amount": amount,
            "turnover_rate": f(38),
            "amplitude": f(43),
            "float_mv": f(44),
            "total_mv": f(45),
            "volume_ratio": f(49),
            "avg_price": f(51),
            "limit_up": limit_up,
            "limit_down": limit_down,
            "bid1": bid1,
            "bid1_volume": bid1_volume,
            "seal_amount": bid1 * bid1_volume if is_limit_up else 0.0,
            "is_limit_up": is_limit_up,
            "is_limit_down": is_limit_down,
            "pct_to_limit_up": pct_to_limit_up,
            "quote_time": fields[30].strip() if len(fields) > 30 else "",
            "bids": [
                {"price": p, "volume": v, "amount": p * v} for p, v in bids
            ],
            "asks": [
                {"price": p, "volume": v, "amount": p * v} for p, v in asks
            ],
        }
    return result


def fetch_stocks(codes: List[str]) -> List[dict]:
    """批量取行情，返回顺序与去重后的 codes 一致。失败返回空列表。"""
    if not codes:
        return []
    ordered = list(dict.fromkeys(to_prefixed(c) for c in codes if c))
    try:
        resp = requests.get(
            _QUOTE_URL + ",".join(ordered), headers=_HEADERS, timeout=5
        )
        # 腾讯返回 GBK 编码；显式解码避免中文名称乱码
        text = resp.content.decode("gbk", errors="replace")
        raw = _parse_tencent(text)
        return [raw[c] for c in ordered if c in raw]
    except Exception as e:  # noqa: BLE001
        print(f"[StockService] 获取行情失败: {e}")
        return []


def fetch_quote(code: str) -> Optional[dict]:
    stocks = fetch_stocks([code])
    return stocks[0] if stocks else None


def quote_plain_map(quotes: List[dict]) -> Dict[str, dict]:
    """带前缀代码 → 纯代码，便于梯队/竞价按纯代码索引。"""
    return {q["code"]: q for q in quotes if q.get("code")}
