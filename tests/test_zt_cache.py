"""连板梯队缓存终结判断：上一交易日缓存不能全天当最终版。

回归场景（2026-12-14 实测）：交易日 09:20 今日涨停池尚无数据，
抓到的是上一交易日梯队并存入当日缓存；旧逻辑 _cache_is_final 对
qdate != today 直接判最终版，普通刷新全天返回旧名单，只有 force
能绕过。修复后上一交易日缓存只在复查间隔内返回，过期重新解析。
"""

from __future__ import annotations

import datetime

import pytest

from backend.services import zt_service
from backend.services.zt_service import ZtService, ZtSnapshot

TODAY = "20261214"
PREV = "20261211"


def _snap(qdate: str, fetched_at: str) -> ZtSnapshot:
    return ZtSnapshot(qdate=qdate, fetched_for=TODAY, fetched_at=fetched_at)


@pytest.fixture(autouse=True)
def _reset_memo(monkeypatch):
    monkeypatch.setattr(zt_service, "_MEMO", None)
    monkeypatch.setattr(zt_service, "_MEMO_TS", 0.0)
    monkeypatch.setattr(
        zt_service,
        "_now_cn",
        lambda: datetime.datetime(2026, 12, 14, 9, 36, 0),
    )


def test_prev_day_cache_is_not_final():
    assert zt_service._cache_is_final(_snap(PREV, "09:20:00"), TODAY) is False


def test_today_cache_final_after_close_only():
    assert zt_service._cache_is_final(_snap(TODAY, "15:05:00"), TODAY) is True
    assert zt_service._cache_is_final(_snap(TODAY, "09:36:00"), TODAY) is False


def test_stale_prev_day_cache_rechecks_and_switches_to_today(monkeypatch):
    cached = _snap(PREV, "09:20:00")  # 16 分钟前抓的上一交易日梯队
    monkeypatch.setattr(zt_service, "_load_cache", lambda today: cached)
    monkeypatch.setattr(
        zt_service,
        "_resolve_trading_day",
        lambda: (TODAY, {"pool": []}, {"pool": []}),
    )
    saved = []
    monkeypatch.setattr(zt_service, "_save_cache", saved.append)

    snap = ZtService.fetch_snapshot(force=False)

    assert snap is not None and snap.qdate == TODAY
    assert saved and saved[0].qdate == TODAY


def test_fresh_prev_day_cache_returned_without_upstream(monkeypatch):
    cached = _snap(PREV, "09:34:00")  # 2 分钟前，仍在复查间隔内
    monkeypatch.setattr(zt_service, "_load_cache", lambda today: cached)

    def _boom():
        raise AssertionError("复查间隔内不应请求上游")

    monkeypatch.setattr(zt_service, "_resolve_trading_day", _boom)

    snap = ZtService.fetch_snapshot(force=False)

    assert snap is cached
