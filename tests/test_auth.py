from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_business_requires_login(client):
    assert client.get("/api/config").status_code == 401
    assert client.get("/api/quotes").status_code == 401
    assert client.get("/api/zt/snapshot").status_code == 401
    assert client.get("/api/admin/users").status_code == 401


def test_login_force_password_change_then_access(client):
    r = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin"}
    )
    assert r.status_code == 200
    assert r.json()["user"]["must_change_password"] is True
    set_cookie = r.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "samesite=lax" in set_cookie.lower()

    assert client.get("/api/config").status_code == 403
    assert client.get("/api/config").json()["detail"] == "password_change_required"

    r = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin", "new_password": "short"},
    )
    assert r.status_code == 400

    r = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin", "new_password": "admin12345"},
    )
    assert r.status_code == 200
    assert r.json()["user"]["must_change_password"] is False
    r = client.get("/api/config")
    assert r.status_code == 200
    assert len(r.json()["stock_list"]) == 36
    assert client.get("/api/auth/me").json()["user"]["must_change_password"] is False

    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/config").status_code == 401


def test_bad_login_and_origin_guard(client):
    r = client.post(
        "/api/auth/login", json={"username": "admin", "password": "wrong"}
    )
    assert r.status_code == 401
    r = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "admin"},
        headers={"Origin": "http://evil.example"},
    )
    assert r.status_code == 403


def test_admin_permissions(admin_client, make_user):
    user = make_user()
    assert admin_client.get("/api/admin/users").status_code == 200
    assert user.get("/api/admin/users").status_code == 403

    users = admin_client.get("/api/admin/users").json()["users"]
    created = next(u for u in users if u["username"] == "user1")
    assert created["is_admin"] is False


def test_promote_and_demote_user(admin_client, make_user):
    user = make_user("carol")
    users = admin_client.get("/api/admin/users").json()["users"]
    carol = next(u for u in users if u["username"] == "carol")
    assert carol["is_admin"] is False

    r = admin_client.patch(
        f"/api/admin/users/{carol['id']}", json={"is_admin": True}
    )
    assert r.status_code == 200 and r.json()["user"]["is_admin"] is True
    assert user.get("/api/admin/users").status_code == 200

    r = admin_client.patch(
        f"/api/admin/users/{carol['id']}", json={"is_admin": False}
    )
    assert r.status_code == 200 and r.json()["user"]["is_admin"] is False
    assert user.get("/api/admin/users").status_code == 403


def test_watchlist_isolation(admin_client, make_user):
    user = make_user("alice")
    admin_codes = admin_client.get("/api/config").json()["stock_list"]
    user_codes = user.get("/api/config").json()["stock_list"]
    assert len(admin_codes) == 36
    assert user_codes == ["sh600519"]

    target = "sz000001"
    assert target not in admin_codes
    r = user.post("/api/config/add", json={"code": target})
    assert r.status_code == 200 and r.json()["added"] is True
    assert target in user.get("/api/config").json()["stock_list"]
    assert target not in admin_client.get("/api/config").json()["stock_list"]

    # 重复添加幂等
    r = user.post("/api/config/add", json={"code": target})
    assert r.status_code == 200 and r.json()["added"] is False

    # 删除不影响管理员
    r = user.post("/api/config/remove", json={"code": target})
    assert r.status_code == 200 and r.json()["removed"] is True
    assert target not in user.get("/api/config").json()["stock_list"]
    assert len(admin_client.get("/api/config").json()["stock_list"]) == 36


def test_disabled_user_and_reset(admin_client, make_user):
    user = make_user("bob", "bob12345")
    info = admin_client.get("/api/admin/users").json()["users"]
    bob = next(u for u in info if u["username"] == "bob")
    r = admin_client.patch(f"/api/admin/users/{bob['id']}", json={"is_active": False})
    assert r.status_code == 200
    assert user.get("/api/config").status_code == 401

    admin_client.patch(f"/api/admin/users/{bob['id']}", json={"is_active": True})
    r = admin_client.post(
        f"/api/admin/users/{bob['id']}/reset-password",
        json={"password": "bob123456"},
    )
    assert r.status_code == 200

    fresh = TestClient(admin_client.app)
    assert (
        fresh.post(
            "/api/auth/login", json={"username": "bob", "password": "bob12345x"}
        ).status_code
        == 401
    )
    r = fresh.post(
        "/api/auth/login", json={"username": "bob", "password": "bob123456"}
    )
    assert r.status_code == 200
    assert r.json()["user"]["must_change_password"] is True


def test_cannot_disable_self_or_last_admin(admin_client):
    me = admin_client.get("/api/auth/me").json()["user"]
    r = admin_client.patch(
        f"/api/admin/users/{me['id']}", json={"is_active": False}
    )
    assert r.status_code == 400
    r = admin_client.patch(
        f"/api/admin/users/{me['id']}", json={"is_admin": False}
    )
    assert r.status_code == 400


def test_invalid_stock_code(admin_client):
    r = admin_client.post("/api/config/add", json={"code": "not-a-code"})
    assert r.status_code == 400
    r = admin_client.put("/api/config", json={"stock_list": ["sh600519", "bad"]})
    assert r.status_code == 400
