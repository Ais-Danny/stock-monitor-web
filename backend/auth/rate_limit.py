"""登录失败限流（单进程内存，配合单 worker 部署）。"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

WINDOW_SECONDS = 300
MAX_FAILURES = 5


class LoginRateLimiter:
    def __init__(self, window_seconds: int = WINDOW_SECONDS, max_failures: int = MAX_FAILURES):
        self._window = window_seconds
        self._max = max_failures
        self._lock = threading.Lock()
        self._failures: Dict[str, Deque[float]] = defaultdict(deque)

    def retry_after(self, key: str) -> int:
        with self._lock:
            now = time.monotonic()
            queue = self._failures.get(key)
            if not queue:
                return 0
            while queue and now - queue[0] > self._window:
                queue.popleft()
            if len(queue) < self._max:
                return 0
            return max(1, int(self._window - (now - queue[0])) + 1)

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            queue = self._failures[key]
            while queue and now - queue[0] > self._window:
                queue.popleft()
            queue.append(now)
            # 只保留最近 max 次失败记录。旧逻辑在超过 2*max 时整键删除，
            # 等于攻击者多试几次就能把自己的限流清零（2026-12-14 审查发现）。
            while len(queue) > self._max:
                queue.popleft()

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


login_limiter = LoginRateLimiter()
