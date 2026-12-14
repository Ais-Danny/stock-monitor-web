"""有界 TTL 缓存 + 按 key 单飞。"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Callable, Hashable, Optional


class UpstreamError(RuntimeError):
    """上游失败（用于 trades 等需要保留旧数据的接口）。"""


@dataclass
class CacheResult:
    value: Any
    status: str  # HIT / MISS / STALE
    age_ms: int


@dataclass
class _Entry:
    value: Any
    expires_at: float
    stored_at: float


class TTLCache:
    def __init__(self, maxsize: int = 500):
        self.maxsize = max(1, maxsize)
        self._lock = threading.RLock()
        self._entries: "OrderedDict[Hashable, _Entry]" = OrderedDict()
        self._key_locks: dict[Hashable, threading.Lock] = {}

    def _trim(self) -> None:
        while len(self._entries) > self.maxsize:
            evicted, _ = self._entries.popitem(last=False)
            # 同步回收单飞锁，避免 _key_locks 随 key 数量无界增长；
            # 正在被持有的锁跳过（下次 trim 再试），不影响单飞语义。
            lock = self._key_locks.get(evicted)
            if lock is not None and lock.acquire(blocking=False):
                try:
                    self._key_locks.pop(evicted, None)
                finally:
                    lock.release()

    def get_or_load(
        self,
        key: Hashable,
        ttl_seconds: float,
        loader: Callable[[], Any],
        stale_ok: bool = True,
    ) -> CacheResult:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and entry.expires_at > now:
                # 命中也要刷新 LRU 顺序，否则热点 key 会被冷 key 挤掉
                self._entries.move_to_end(key)
                return CacheResult(
                    entry.value, "HIT", int((now - entry.stored_at) * 1000)
                )
            key_lock = self._key_locks.get(key)
            if key_lock is None:
                key_lock = threading.Lock()
                self._key_locks[key] = key_lock

        with key_lock:
            now = time.monotonic()
            with self._lock:
                entry = self._entries.get(key)
                if entry is not None and entry.expires_at > now:
                    self._entries.move_to_end(key)
                    return CacheResult(
                        entry.value, "HIT", int((now - entry.stored_at) * 1000)
                    )
            try:
                value = loader()
            except Exception:
                with self._lock:
                    old = self._entries.get(key)
                if stale_ok and old is not None:
                    return CacheResult(
                        old.value,
                        "STALE",
                        int((time.monotonic() - old.stored_at) * 1000),
                    )
                raise
            stored_at = time.monotonic()
            with self._lock:
                self._entries[key] = _Entry(
                    value=value,
                    expires_at=stored_at + max(0.1, ttl_seconds),
                    stored_at=stored_at,
                )
                self._entries.move_to_end(key)
                self._trim()
            return CacheResult(value, "MISS", 0)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._key_locks.clear()
