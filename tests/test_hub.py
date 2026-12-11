from __future__ import annotations

import threading
import time

from backend.services import quote_hub as qh
from backend.services.common import INDICES
from backend.settings import Settings
from backend.services.quote_hub import QuoteHub


def test_hub_union_and_single_flight(monkeypatch, tmp_path):
    calls: list[list[str]] = []

    def fake_fetch(codes):
        calls.append(list(codes))
        return [
            {"prefixed": c, "code": c[2:], "name": c, "now": 10.0} for c in codes
        ]

    monkeypatch.setattr(qh.stock_service, "fetch_stocks", fake_fetch)
    settings = Settings(
        database_url="sqlite:///./data/unused.db",
        data_dir=tmp_path,
        quote_hub_enabled=False,
    )
    hub = QuoteHub(settings)
    hub.mark_active(1, lambda: ["sh600519"])
    hub.mark_active(2, lambda: ["sz300750"])
    hub.refresh_union()

    assert len(calls) == 1
    union = set(calls[0])
    assert {"sh600519", "sz300750", *INDICES} <= union

    calls.clear()

    def read():
        hub.get_quotes(["sh600519", "sz300750", *INDICES])

    threads = [threading.Thread(target=read) for _ in range(30)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(calls) == 0

    # 并发 force 只触发一次上游
    calls.clear()
    hub._last_cycle_mono = 0.0
    threads = [
        threading.Thread(
            target=lambda: hub.get_quotes(
                ["sh600519", "sz300750", *INDICES], force=True
            )
        )
        for _ in range(20)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(calls) == 1


def test_hub_presence_expiry_and_transient(monkeypatch, tmp_path):
    calls: list[list[str]] = []

    def fake_fetch(codes):
        calls.append(list(codes))
        return [
            {"prefixed": c, "code": c[2:], "name": c, "now": 10.0} for c in codes
        ]

    monkeypatch.setattr(qh.stock_service, "fetch_stocks", fake_fetch)
    settings = Settings(
        database_url="sqlite:///./data/unused.db",
        data_dir=tmp_path,
        quote_hub_enabled=False,
        presence_ttl_seconds=0,
    )
    hub = QuoteHub(settings)
    hub.mark_active(1, lambda: ["sh600519"])
    time.sleep(0.01)
    hub.refresh_union()
    # presence TTL=0 -> 用户被清理，只剩指数
    assert "sh600519" not in hub._union_codes()

    hub.register_transient(2, ["sz000001"])
    assert "sz000001" in hub._union_codes()


def test_quote_hub_force_grace(tmp_path, monkeypatch):
    monkeypatch.setattr(
        qh.stock_service,
        "fetch_stocks",
        lambda codes: [
            {"prefixed": c, "code": c[2:], "name": c, "now": 1.0} for c in codes
        ],
    )
    settings = Settings(
        database_url="sqlite:///./data/unused.db",
        data_dir=tmp_path,
        quote_hub_enabled=False,
    )
    hub = QuoteHub(settings)
    hub.mark_active(1, lambda: ["sh600519"])
    hub.refresh_union()
    states = [hub.get_quotes(["sh600519"], force=True).hit for _ in range(5)]
    assert all(states)
