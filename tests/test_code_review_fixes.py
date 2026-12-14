"""2026-12-14 代码审查修复的回归测试。"""

from __future__ import annotations

from backend.auth.rate_limit import LoginRateLimiter
from backend.services import ranking_service, zt_service
from backend.services.cache import TTLCache
from backend.services.chart_service import ChartService
from backend.services.kline_service import KlineService
from backend.services.ranking_service import RankingService


def test_rate_limiter_not_reset_by_more_failures():
    """旧逻辑失败超过 2*max 次整键删除，限流被清零。"""
    limiter = LoginRateLimiter(window_seconds=300, max_failures=5)
    for _ in range(20):
        limiter.record_failure("u@1.2.3.4")
    assert limiter.retry_after("u@1.2.3.4") > 0


def test_bj_prefix_not_mangled_to_sz():
    assert ChartService._tencent_code("bj920001") == "bj920001"
    assert ChartService._tencent_code("920001") == "bj920001"
    assert ChartService._tencent_code("600519") == "sh600519"
    assert KlineService._sina_symbol("bj430047") == "bj430047"
    assert KlineService._sina_symbol("000001") == "sz000001"


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def test_ranking_falls_back_to_delay_host(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if "push2.eastmoney" in url and "push2delay" not in url:
            raise ConnectionError("502")
        return _Resp({
            "data": {"diff": [{
                "f12": "000001", "f13": 0, "f14": "平安银行",
                "f2": 11.0, "f3": 1.0, "f22": 0.5, "f5": 100, "f6": 1000,
            }]}
        })

    monkeypatch.setattr(ranking_service, "get_with_retry", fake_get)
    rows = RankingService.fetch_speed_rank(60)
    assert rows and rows[0]["code"] == "sz000001"
    assert len(calls) == 2


def test_ranking_failure_returns_none_not_empty(monkeypatch):
    def fake_get(url, **kwargs):
        raise ConnectionError("down")

    monkeypatch.setattr(ranking_service, "get_with_retry", fake_get)
    assert RankingService.fetch_speed_rank(60) is None


def test_prev_snapshot_failure_not_memoized(monkeypatch):
    monkeypatch.setattr(zt_service, "_PREV_MEMO", {})
    monkeypatch.setattr(zt_service, "_fetch_pool", lambda url, date: None)
    # CACHE_DIR 指向不存在目录，避免读到真实缓存
    monkeypatch.setattr(zt_service, "CACHE_DIR", zt_service.CACHE_DIR / "nope-xyz")
    assert zt_service.ZtService.fetch_previous_snapshot("20261214") is None
    assert "20261214" not in zt_service._PREV_MEMO


def test_ttl_cache_hit_refreshes_lru():
    cache = TTLCache(maxsize=2)
    cache.get_or_load("a", 60, lambda: 1)
    cache.get_or_load("b", 60, lambda: 2)
    cache.get_or_load("a", 60, lambda: 99)  # HIT，应把 a 挪到最新
    cache.get_or_load("c", 60, lambda: 3)   # 挤掉最旧的 b 而不是 a
    assert cache.get_or_load("a", 60, lambda: 99).status == "HIT"
    assert cache.get_or_load("b", 60, lambda: 2).status == "MISS"
