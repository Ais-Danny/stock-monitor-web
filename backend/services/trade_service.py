"""最近成交（逐笔明细）。

主源：腾讯逐笔分页接口 `stock.gtimg.cn/data/index.php?appn=detail`。
备源：东方财富 push2 details/get。

腾讯的分页是按时间正序的，`p=0` 是最早一页，因此需要先定位“最后一页”。
本模块对每只股票缓存最后页号，盘中每次只多探测 1 页即可跟上最新成交；
跨交易日或缓存失效（末页返回空）时重新做一次指数+二分定位。

东财 push2 在部分网络会被 RST，继续保留为备源。
"""

from __future__ import annotations

import re
import threading
import time
from typing import Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .common import UA, to_prefixed
from .kline_service import KlineService

_TX_HEADERS = {
    "User-Agent": UA,
    "Referer": "http://stockapp.finance.qq.com/",
}
_TX_URL = "http://stock.gtimg.cn/data/index.php"
_TX_PAGE = 70
_TX_MAX_PAGES = 512

_EM_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://quote.eastmoney.com/",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

_SIDE = {"1": "S", "2": "B"}
_BACKOFF = (3.0, 6.0, 12.0, 24.0, 30.0)

_lock = threading.Lock()
_fail_count = 0
_fail_until = 0.0
_last_err_log = 0.0
_local = threading.local()

# 每只股票最后页号缓存
_page_cache: Dict[str, int] = {}
_page_lock = threading.RLock()

_TX_RE = re.compile(r'=\[(\d+),\s*"(.*)"\s*\]', re.S)


def _build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=2, connect=2, read=2, backoff_factor=0.3,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=2, pool_maxsize=4)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update(_EM_HEADERS)
    return session


def _tx_session() -> requests.Session:
    session = getattr(_local, "tx_session", None)
    if session is None:
        session = requests.Session()
        session.headers.update(_TX_HEADERS)
        _local.tx_session = session
    return session


def _session() -> requests.Session:
    session = getattr(_local, "session", None)
    if session is None:
        session = _build_session()
        _local.session = session
    return session


def _can_request() -> bool:
    with _lock:
        return time.time() >= _fail_until


def _note_success() -> None:
    global _fail_count
    with _lock:
        _fail_count = 0


def _note_failure(err) -> None:
    global _fail_count, _fail_until, _last_err_log
    with _lock:
        _fail_count = min(_fail_count + 1, len(_BACKOFF))
        delay = _BACKOFF[_fail_count - 1]
        _fail_until = time.time() + delay
        now = time.time()
        should_log = now - _last_err_log >= 30
        if should_log:
            _last_err_log = now
    if should_log:
        print(
            f"[TradeService] 获取最近成交失败（连续 {_fail_count} 次，"
            f"{delay:.0f}s 后重试）: {err}"
        )


# ── 腾讯逐笔 ──

def _tx_page(code: str, page: int) -> Optional[List[dict]]:
    """取腾讯逐笔的某一页；请求失败返回 None，无数据返回 []。"""
    try:
        resp = _tx_session().get(
            _TX_URL,
            params={
                "appn": "detail",
                "action": "data",
                "c": code,
                "p": page,
            },
            timeout=5,
        )
        text = resp.content.decode("gbk", errors="replace")
        if not text.strip():
            return []
        match = _TX_RE.search(text)
        if not match:
            return []
        payload = match.group(2)
        if not payload:
            return []
        rows: List[dict] = []
        for seg in payload.split("|"):
            parts = seg.split("/")
            if len(parts) < 6:
                continue
            try:
                price = float(parts[2])
                volume = int(float(parts[4]))
            except (TypeError, ValueError):
                continue
            if price <= 0 or volume <= 0:
                continue
            try:
                amount = float(parts[5])
            except (TypeError, ValueError):
                amount = price * volume * 100
            if amount <= 0:
                amount = price * volume * 100
            side = parts[6].strip().upper()[:1] if len(parts) > 6 else "M"
            if side not in ("B", "S", "M"):
                side = "M"
            rows.append({
                "time": parts[1].strip(),
                "price": price,
                "volume": volume,
                "amount": amount,
                "side": side,
            })
        return rows
    except Exception:  # noqa: BLE001
        return None


def _discover_last_page(code: str) -> int:
    """指数探测 + 二分，定位腾讯逐笔的最后一页。"""
    first = _tx_page(code, 0)
    if first is None:
        return -1
    if not first:
        return -1
    if len(first) < _TX_PAGE:
        return 0

    lo = 0
    hi = 1
    while hi <= _TX_MAX_PAGES:
        rows = _tx_page(code, hi)
        if rows is None:
            # 网络错误：用已知的最后一页兜底
            return lo
        if not rows:
            break
        if len(rows) < _TX_PAGE:
            return hi
        lo = hi
        hi *= 2
    hi = min(hi, _TX_MAX_PAGES)
    # 在 (lo, hi) 中找最后一个非空页
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        rows = _tx_page(code, mid)
        if rows is None:
            return lo
        if rows:
            if len(rows) < _TX_PAGE:
                return mid
            lo = mid
        else:
            hi = mid
    return lo


def _fetch_tencent_trades(code: str, limit: int) -> Optional[List[dict]]:
    last = _page_cache.get(code)
    rows: Optional[List[dict]] = None

    if last is not None and last >= 0:
        rows = _tx_page(code, last)
        if rows is None:
            return None
        if not rows:
            # 跨交易日 / 页数变化，重新定位
            last = None

    if last is None:
        last = _discover_last_page(code)
        if last < 0:
            return []
        rows = _tx_page(code, last)
        if rows is None:
            return None

    # 当前页已满则向后探测（盘中每 3 秒调用，通常最多新增 1 页）
    probes = 0
    while len(rows or []) >= _TX_PAGE and probes < 6:
        nxt = _tx_page(code, last + 1)
        if nxt is None:
            break
        if not nxt:
            break
        last += 1
        probes += 1
        rows = nxt

    with _page_lock:
        _page_cache[code] = last

    if not rows:
        return []

    # 最后一页可能不足 limit 条（例如尾页只有 5 笔），向前并入上一页
    collected = list(rows)
    page = last
    while len(collected) < limit and page > 0:
        page -= 1
        prev = _tx_page(code, page)
        if not prev:
            break
        collected = prev + collected

    collected.sort(key=lambda item: item["time"])
    return collected[-limit:][::-1]


# ── 东财逐笔（备源） ──

def _fetch_eastmoney_trades(code: str, limit: int) -> Optional[List[dict]]:
    if not _can_request():
        return None
    secid = f"0.{code[2:]}" if code.startswith(("bj", "92")) else KlineService._eastmoney_secid(code)
    url = (
        "https://push2.eastmoney.com/api/qt/stock/details/get"
        f"?secid={secid}&fields1=f1,f2,f3,f4"
        f"&fields2=f51,f52,f53,f54,f55&pos=-{int(limit)}"
    )
    try:
        resp = _session().get(url, timeout=(3, 5))
        raw = resp.json()
        _note_success()
        if raw.get("data") is None:
            return None
        rows = raw["data"].get("details") or []
        trades: List[dict] = []
        for line in rows:
            parts = line.split(",")
            if len(parts) < 5:
                continue
            try:
                price = float(parts[1])
                volume = int(float(parts[2]))
            except (TypeError, ValueError):
                continue
            if price <= 0 or volume <= 0:
                continue
            trades.append({
                "time": parts[0].strip(),
                "price": price,
                "volume": volume,
                "amount": price * volume * 100,
                "side": _SIDE.get(parts[4], "M"),
            })
        if rows and not trades:
            return None
        trades.sort(key=lambda t: t["time"], reverse=True)
        return trades[:limit]
    except Exception as e:  # noqa: BLE001
        _note_failure(e)
        return None


class TradeService:
    @staticmethod
    def fetch_trades(code: str, limit: int = 10) -> Optional[List[dict]]:
        """返回 None = 请求失败（保留旧数据）；[] = 成功但无成交。"""
        if limit <= 0:
            return []
        code = to_prefixed(code)
        tencent = _fetch_tencent_trades(code, limit)
        if tencent is not None:
            return tencent
        return _fetch_eastmoney_trades(code, limit)
