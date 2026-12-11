from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.scripts.bootstrap import seed_database
from backend.settings import Settings


def make_settings(tmp_path: Path) -> Settings:
    db_path = (tmp_path / "test.db").as_posix()
    return Settings(
        database_url=f"sqlite:///{db_path}",
        data_dir=tmp_path,
        auto_create_schema=True,
        quote_hub_enabled=False,
        cookie_secure=False,
    )


@pytest.fixture()
def app(tmp_path):
    settings = make_settings(tmp_path)
    app = create_app(settings)
    app.state.db.create_all()
    seed_database(app.state.db, settings)
    yield app
    app.state.db.dispose()


@pytest.fixture()
def client(app):
    return TestClient(app)


@pytest.fixture()
def admin_client(app):
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200, r.text
    r = c.post(
        "/api/auth/change-password",
        json={"current_password": "admin", "new_password": "admin12345"},
    )
    assert r.status_code == 200, r.text
    return c


@pytest.fixture()
def make_user(app, admin_client):
    created: list[TestClient] = []

    def _make(username: str = "user1", password: str = "user12345") -> TestClient:
        r = admin_client.post(
            "/api/admin/users",
            json={
                "username": username,
                "password": password,
                "display_name": username,
                "is_admin": False,
                "force_change": True,
            },
        )
        assert r.status_code == 200, r.text
        c = TestClient(app)
        r = c.post(
            "/api/auth/login", json={"username": username, "password": password}
        )
        assert r.status_code == 200, r.text
        r = c.post(
            "/api/auth/change-password",
            json={"current_password": password, "new_password": password + "x"},
        )
        assert r.status_code == 200, r.text
        created.append(c)
        return c

    yield _make
