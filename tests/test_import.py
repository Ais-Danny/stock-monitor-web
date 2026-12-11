from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from backend.services import ths_service
from backend.validation import normalize_import_code


def test_normalize_import_code_formats():
    assert normalize_import_code("600519") == "sh600519"
    assert normalize_import_code("sh600519") == "sh600519"
    assert normalize_import_code("SH600519") == "sh600519"
    assert normalize_import_code("600519.SH") == "sh600519"
    assert normalize_import_code("600519.SS") == "sh600519"
    assert normalize_import_code("000001.SZ") == "sz000001"
    assert normalize_import_code("830799.BJ") == "bj830799"
    assert normalize_import_code("bad") is None
    assert normalize_import_code("60051") is None


def test_rsa_encrypt_roundtrip():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    body = pem.replace("-----BEGIN PUBLIC KEY-----", "").replace(
        "-----END PUBLIC KEY-----", ""
    ).replace("\n", "")
    encrypted = ths_service._rsa_encrypt(body, "123456")
    plain = key.decrypt(base64.b64decode(encrypted), padding.PKCS1v15())
    assert plain == b"123456"


def test_parse_xml_error_message():
    with pytest.raises(ths_service.ThsError) as exc:
        ths_service._parse_xml('<root><ret code="1" msg="密码错误"/></root>', "登录")
    assert "密码错误" in str(exc.value)


class _FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise ths_service.requests.HTTPError("http error")

    def json(self):
        return self._payload


def test_fetch_self_stocks_market_mapping(monkeypatch):
    payload = {
        "errorCode": 0,
        "result": [
            {"code": "600519", "marketid": "17"},
            {"code": "000001", "marketid": "33"},
            {"code": "830799", "marketid": "71"},
            {"code": "510300", "marketid": "20"},
            {"code": "600519", "marketid": "17"},
            {"code": "399001", "marketid": "48"},
            {"code": "00700", "marketid": "55"},
            {"code": "abc", "marketid": "17"},
        ],
    }
    monkeypatch.setattr(
        ths_service.requests, "get", lambda *a, **k: _FakeResponse(payload)
    )
    codes, skipped = ths_service.fetch_self_stocks({"userid": "1"})
    assert codes == ["sh600519", "sz000001", "bj830799", "sh510300"]
    assert skipped == 3


def test_fetch_self_stocks_auth_error(monkeypatch):
    payload = {"errorCode": 401, "errorMsg": "登录失效", "result": []}
    monkeypatch.setattr(
        ths_service.requests, "get", lambda *a, **k: _FakeResponse(payload)
    )
    with pytest.raises(ths_service.ThsAuthError):
        ths_service.fetch_self_stocks({"userid": "1"})


def test_import_append_and_replace(make_user):
    user = make_user("importer")
    assert user.get("/api/config").json()["stock_list"] == ["sh600519"]

    r = user.post(
        "/api/config/import",
        json={"codes": ["600519", "000001.SZ", "600519", "bad"], "mode": "append"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["imported"] == 1
    assert body["skipped"] == 1
    assert body["invalid"] == 1
    assert body["total"] == 2
    assert body["config"]["stock_list"] == ["sh600519", "sz000001"]

    r = user.post(
        "/api/config/import",
        json={"codes": ["600519.SS", "000001", "830799.BJ"], "mode": "replace"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["imported"] == 3
    assert body["total"] == 3
    assert body["config"]["stock_list"] == [
        "sh600519",
        "sz000001",
        "bj830799",
    ]


def test_import_validation(make_user):
    user = make_user("importbad")
    assert user.post(
        "/api/config/import", json={"codes": [], "mode": "append"}
    ).status_code == 400
    assert user.post(
        "/api/config/import", json={"codes": ["bad"], "mode": "append"}
    ).status_code == 400
    assert user.post(
        "/api/config/import", json={"codes": ["600519"], "mode": "merge"}
    ).status_code == 400
    too_many = [f"{i:06d}" for i in range(1001)]
    assert user.post(
        "/api/config/import", json={"codes": too_many, "mode": "replace"}
    ).status_code == 400


def test_ths_sync_uses_cookie_cache(app, make_user, monkeypatch):
    user = make_user("thssync")
    app.state.ths_limiter = ths_service.ThsRateLimiter(min_interval=0)
    calls = {"login": 0}

    def fake_login(username, password):
        calls["login"] += 1
        assert username == "13800000000"
        assert password == "secret123"
        return {"userid": "u1", "sessionid": "s1"}

    def fake_fetch(cookies):
        assert cookies["userid"] == "u1"
        return ["sh600519", "sz000001"], 2

    monkeypatch.setattr(ths_service, "login", fake_login)
    monkeypatch.setattr(ths_service, "fetch_self_stocks", fake_fetch)

    r = user.post(
        "/api/config/import/ths",
        json={"username": "13800000000", "password": "secret123"},
    )
    assert r.status_code == 200, r.text
    assert r.json() == {
        "codes": ["sh600519", "sz000001"],
        "count": 2,
        "skipped": 2,
        "cached": False,
    }

    r = user.post("/api/config/import/ths", json={})
    assert r.status_code == 200, r.text
    assert r.json()["cached"] is True
    assert calls["login"] == 1


def test_ths_sync_requires_credentials(app, make_user):
    user = make_user("thsnocache")
    app.state.ths_limiter = ths_service.ThsRateLimiter(min_interval=0)
    r = user.post("/api/config/import/ths", json={})
    assert r.status_code == 400
    assert "账号和密码" in r.json()["detail"]
