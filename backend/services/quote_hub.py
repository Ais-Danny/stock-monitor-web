"""服务端行情 Hub。

- 所有活跃登录用户的自选并集 + 指数 + 临时需求，单线程批量刷新上游；
- 客户端 /api/quotes 只读缓存；缺失/过期时由 leader 单飞抓取；
- 多客户端不会按人数放大腾讯请求。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ..settings import Settings
from ..timeutil import is_trading_time
from . import stock_service
from .common import INDICES, to_prefixed

BATCH_SIZE = 60
# 多个客户端几乎同时强制刷新时，只让首个请求真正抓取
FORCE_GRACE_SECONDS = 1.0


@dataclass
class _Active:
    codes: List[str]
    last_seen: float


@dataclass
class _Entry:
    quote: dict
    fetched_mono: float
    fetched_wall: float


@dataclass
class QuoteResult:
    quotes: List[dict]
    ts: float
    age_ms: int
    stale: bool
    missing: List[str]
    hit: bool


@dataclass
class _Transient:
    codes: List[str]
    expires_at: float


class QuoteHub:
    def __init__(self, settings: Settings, indices: Sequence[str] = INDICES):
        self.settings = settings
        self.indices = [to_prefixed(c) for c in indices]
        self._lock = threading.RLock()
        self._refresh_lock = threading.Lock()
        self._active: Dict[int, _Active] = {}
        self._transient: Dict[int, _Transient] = {}
        self._entries: Dict[str, _Entry] = {}
        self._wall_ts = 0.0
        self._last_cycle_mono = 0.0
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._started = False

    # ── 生命周期 ──

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
        self._thread = threading.Thread(
            target=self._loop, name="QuoteHub", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=3)

    # ── 活跃用户 / 临时需求 ──

    def mark_active(self, user_id: int, watchlist_loader: Callable[[], List[str]]) -> None:
        now = time.monotonic()
        new_user = False
        with self._lock:
            active = self._active.get(user_id)
            if active is not None:
                active.last_seen = now
                return
            new_user = True
        codes = watchlist_loader() or []
        with self._lock:
            self._active[user_id] = _Active(
                codes=[to_prefixed(c) for c in codes], last_seen=now
            )
        if new_user:
            self._wake.set()

    def update_watchlist(self, user_id: int, codes: Sequence[str]) -> None:
        with self._lock:
            active = self._active.get(user_id)
            if active is None:
                return
            active.codes = [to_prefixed(c) for c in codes]
            active.last_seen = time.monotonic()
        self._wake.set()

    def remove_user(self, user_id: int) -> None:
        with self._lock:
            self._active.pop(user_id, None)
            self._transient.pop(user_id, None)

    def register_transient(self, user_id: int, codes: Sequence[str]) -> None:
        now = time.monotonic()
        unique = [to_prefixed(c) for c in dict.fromkeys(codes)]
        changed = False
        with self._lock:
            old = self._transient.get(user_id)
            if (
                old is None
                or old.codes != unique
                or old.expires_at <= now
            ):
                changed = True
            self._transient[user_id] = _Transient(
                codes=unique,
                expires_at=now + self.settings.transient_demand_ttl_seconds,
            )
        if changed:
            self._wake.set()

    def get_watchlist(self, user_id: int) -> Optional[List[str]]:
        with self._lock:
            active = self._active.get(user_id)
            return list(active.codes) if active is not None else None

    # ── 缓存读取 ──

    def get_quotes(self, codes: Sequence[str], force: bool = False) -> QuoteResult:
        requested = list(dict.fromkeys(to_prefixed(c) for c in codes if c))
        if not requested:
            return QuoteResult([], self._wall_ts, 0, False, [], True)

        interval = (
            self.settings.quote_interval_trading
            if is_trading_time()
            else self.settings.quote_interval_idle
        )
        started = time.monotonic()

        with self._lock:
            if not force and self._all_fresh(requested, interval):
                return self._result(requested, hit=True, interval=interval)
            if (
                force
                and self._all_present(requested)
                and (
                    self._last_cycle_mono >= started
                    or time.monotonic() - self._last_cycle_mono <= FORCE_GRACE_SECONDS
                )
            ):
                return self._result(requested, hit=True, interval=interval)

        with self._refresh_lock:
            with self._lock:
                if not force and self._all_fresh(requested, interval):
                    return self._result(requested, hit=True, interval=interval)
                if (
                    force
                    and self._all_present(requested)
                    and (
                        self._last_cycle_mono >= started
                        or time.monotonic() - self._last_cycle_mono <= FORCE_GRACE_SECONDS
                    )
                ):
                    return self._result(requested, hit=True, interval=interval)
                to_fetch = (
                    list(requested)
                    if force
                    else [
                        code
                        for code in requested
                        if not self._is_fresh(code, interval)
                    ]
                )
            if to_fetch:
                try:
                    self._fetch_and_store(to_fetch)
                except Exception as exc:  # noqa: BLE001
                    print(f"[QuoteHub] 请求级刷新失败: {exc}")
                with self._lock:
                    self._last_cycle_mono = time.monotonic()

        return self._result(requested, hit=False, interval=interval)

    # ── 后台节拍 ──

    def _loop(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                has_active = bool(self._active)
            if not has_active:
                self._wake.wait(1.0)
                self._wake.clear()
                continue
            interval = (
                self.settings.quote_interval_trading
                if is_trading_time()
                else self.settings.quote_interval_idle
            )
            self._wake.wait(interval)
            if self._stop.is_set():
                break
            self._wake.clear()
            try:
                self.refresh_union()
            except Exception as exc:  # noqa: BLE001
                print(f"[QuoteHub] 后台刷新失败: {exc}")

    def refresh_union(self) -> None:
        with self._refresh_lock:
            codes = self._union_codes()
            if not codes:
                return
            self._fetch_and_store(codes)
            with self._lock:
                self._last_cycle_mono = time.monotonic()
                # 清理长期无人需求的行情条目：_entries 旧逻辑只增不减，
                # 梯队/搜索点过的股票会永久驻留内存。保留并集内与
                # 最近 1 小时内抓取过的（详情页临时需求靠 transient 续命）。
                keep = set(codes)
                cutoff = time.monotonic() - 3600
                for code in list(self._entries):
                    if code not in keep and self._entries[code].fetched_mono < cutoff:
                        self._entries.pop(code, None)

    # ── 内部 ──

    def _union_codes(self) -> List[str]:
        now = time.monotonic()
        codes: List[str] = list(self.indices)
        with self._lock:
            for user_id in list(self._active):
                active = self._active[user_id]
                if now - active.last_seen > self.settings.presence_ttl_seconds:
                    self._active.pop(user_id, None)
                    continue
                codes.extend(active.codes)
            for user_id in list(self._transient):
                transient = self._transient[user_id]
                if transient.expires_at <= now:
                    self._transient.pop(user_id, None)
                    continue
                codes.extend(transient.codes)
        return list(dict.fromkeys(codes))

    def _fetch_and_store(self, codes: Sequence[str]) -> None:
        unique = list(dict.fromkeys(to_prefixed(c) for c in codes if c))
        for start in range(0, len(unique), BATCH_SIZE):
            batch = unique[start:start + BATCH_SIZE]
            try:
                data = stock_service.fetch_stocks(batch)
            except Exception as exc:  # noqa: BLE001
                print(f"[QuoteHub] 上游批次失败: {exc}")
                continue
            now = time.monotonic()
            wall = time.time()
            with self._lock:
                for quote in data:
                    key = quote.get("prefixed") or to_prefixed(quote.get("code", ""))
                    if key:
                        self._entries[key] = _Entry(
                            quote=quote, fetched_mono=now, fetched_wall=wall
                        )
                if data:
                    self._wall_ts = max(self._wall_ts, wall)

    def _is_fresh(self, code: str, interval: float) -> bool:
        entry = self._entries.get(code)
        return entry is not None and time.monotonic() - entry.fetched_mono <= interval

    def _all_fresh(self, codes: Sequence[str], interval: float) -> bool:
        return all(self._is_fresh(code, interval) for code in codes)

    def _all_present(self, codes: Sequence[str]) -> bool:
        return all(code in self._entries for code in codes)

    def _result(self, codes: Sequence[str], hit: bool, interval: float) -> QuoteResult:
        now = time.monotonic()
        quotes: List[dict] = []
        missing: List[str] = []
        ages: List[float] = []
        with self._lock:
            for code in codes:
                entry = self._entries.get(code)
                if entry is None:
                    missing.append(code)
                    continue
                quotes.append(entry.quote)
                ages.append(now - entry.fetched_mono)
            ts = self._wall_ts
        age_ms = int(max(ages) * 1000) if ages else 0
        stale = bool(missing) or (bool(ages) and max(ages) > interval)
        return QuoteResult(
            quotes=quotes,
            ts=ts or time.time(),
            age_ms=age_ms,
            stale=stale,
            missing=missing,
            hit=hit,
        )
