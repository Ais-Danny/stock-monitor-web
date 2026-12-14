"""上游接口容错：超时/网关错误重试一次，非可重试状态不重试。"""

from __future__ import annotations

import pytest
import requests

from backend.services import common, stock_service


class _Resp:
    def __init__(self, status_code=200, content=b""):
        self.status_code = status_code
        self.content = content


def _install(monkeypatch, outcomes):
    """outcomes: 依次抛出的异常或返回的 _Resp；记录每次调用的 timeout。"""
    calls = []

    def fake_get(url, headers=None, params=None, timeout=None):
        calls.append(timeout)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(common.requests, "get", fake_get)
    return calls


def test_timeout_then_success_uses_wider_retry_timeout(monkeypatch):
    calls = _install(
        monkeypatch,
        [requests.ReadTimeout("slow"), _Resp(200, b"ok")],
    )
    resp = common.get_with_retry("http://example.test/q", sleep=lambda s: None)
    assert resp.status_code == 200
    assert calls == [common.UPSTREAM_TIMEOUT, common.UPSTREAM_RETRY_TIMEOUT]


def test_gateway_502_then_success_retries(monkeypatch):
    calls = _install(monkeypatch, [_Resp(502), _Resp(200, b"ok")])
    resp = common.get_with_retry("http://example.test/q", sleep=lambda s: None)
    assert resp.status_code == 200
    assert len(calls) == 2


def test_non_retryable_status_returns_immediately(monkeypatch):
    calls = _install(monkeypatch, [_Resp(404)])
    resp = common.get_with_retry("http://example.test/q", sleep=lambda s: None)
    assert resp.status_code == 404
    assert len(calls) == 1


def test_persistent_timeout_raises_after_retry(monkeypatch):
    calls = _install(
        monkeypatch,
        [requests.ConnectTimeout("a"), requests.ConnectTimeout("b")],
    )
    with pytest.raises(requests.ConnectTimeout):
        common.get_with_retry("http://example.test/q", sleep=lambda s: None)
    assert len(calls) == 2


def test_fetch_stocks_recovers_after_first_timeout(monkeypatch):
    fields = [""] * 52
    fields[1] = "贵州茅台"
    fields[2] = "600519"
    fields[3] = "1542.0"
    fields[4] = "1550.0"
    payload = f'v_sh600519="{"~".join(fields)}";'.encode("gbk")
    calls = _install(
        monkeypatch,
        [requests.ReadTimeout("slow"), _Resp(200, payload)],
    )
    quotes = stock_service.fetch_stocks(["sh600519"])
    assert len(calls) == 2
    assert len(quotes) == 1
    assert quotes[0]["name"] == "贵州茅台"
    assert quotes[0]["now"] == 1542.0
