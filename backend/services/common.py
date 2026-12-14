"""数据服务公共工具。"""

from __future__ import annotations

import time
from typing import Optional

import requests


def to_prefixed(code: str) -> str:
    """确保代码带有 sh/sz/bj 前缀。"""
    code = (code or "").strip()
    if code.startswith(("sh", "sz", "bj")):
        return code
    if code.startswith(("0", "3", "1")):
        return "sz" + code
    if code.startswith(("4", "8", "92")):
        return "bj" + code
    return "sh" + code


def plain_code(code: str) -> str:
    """去掉市场前缀，返回 6 位数字代码。"""
    if code and code[:2] in ("sh", "sz", "bj"):
        return code[2:]
    return code or ""


def market_prefix(m, code: str) -> str:
    """东财市场标记 → 前缀（1=沪，其余=深；北交所按代码段判断）。"""
    code = str(code or "")
    if code[:1] in ("4", "8") or code.startswith("92"):
        return "bj"
    try:
        is_sh = int(m) == 1
    except (TypeError, ValueError):
        is_sh = False
    return "sh" if is_sh else "sz"


def safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int = 0) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

# 顶栏固定展示的四大指数
INDICES = ["sh000001", "sz399001", "sz399006", "sh000688"]

# ── 上游行情接口容错 ──
# 2026-12-11 实测：腾讯行情接口在慢网络下约 20s 才返回，而各服务写死的
# 5~6s 单次超时会让行情直接变 stale / 页面变空。统一改为：首次用
# (连接 3.05s, 读取 6s)，超时/连接失败或 429/502/503/504 时退避 0.5s，
# 再以更宽的读取超时 (3.05s, 15s) 重试一次。最坏约 25s 结束一轮抓取，
# QuoteHub 是单飞刷新 + 缓存读，慢一轮只会让数据短暂 stale，不会叠加请求。
UPSTREAM_TIMEOUT = (3.05, 6.0)
UPSTREAM_RETRY_TIMEOUT = (3.05, 15.0)
UPSTREAM_RETRY_BACKOFF_SECONDS = 0.5
_RETRYABLE_STATUS = frozenset({429, 502, 503, 504})


def get_with_retry(
    url: str,
    *,
    headers: Optional[dict] = None,
    params: Optional[dict] = None,
    timeout=UPSTREAM_TIMEOUT,
    retry_timeout=UPSTREAM_RETRY_TIMEOUT,
    attempts: int = 2,
    sleep=time.sleep,
) -> requests.Response:
    """GET 上游接口：瞬时超时/连接失败/网关错误时以更宽超时重试一次。

    非可重试的 HTTP 状态（如 404）直接返回给调用方按原有逻辑处理；
    全部尝试都超时/连接失败时抛最后一次异常，调用方的 except 逻辑不变。
    """
    last_exc: Optional[Exception] = None
    for attempt in range(max(1, attempts)):
        last_attempt = attempt == attempts - 1
        try:
            resp = requests.get(
                url,
                headers=headers,
                params=params,
                timeout=timeout if attempt == 0 else retry_timeout,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_exc = exc
            if last_attempt:
                raise
            sleep(UPSTREAM_RETRY_BACKOFF_SECONDS)
            continue
        if resp.status_code in _RETRYABLE_STATUS and not last_attempt:
            sleep(UPSTREAM_RETRY_BACKOFF_SECONDS)
            continue
        return resp
    raise last_exc  # pragma: no cover - attempts>=1 时不可达
