from __future__ import annotations

import datetime

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.db.models import (
    AuthSession,
    Base,
    User,
    UserPreference,
    WatchlistItem,
)
from backend.scripts.migrate_sqlite_to_mysql import migrate

NOW = datetime.datetime(2026, 12, 11, 8, 0, 0)


def _url(path) -> str:
    return f"sqlite:///{path.as_posix()}"


def _seed(path) -> None:
    engine = create_engine(_url(path))
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        admin = User(
            username="admin",
            display_name="管理员",
            password_hash="hash-admin",
            is_admin=True,
            is_active=True,
            must_change_password=False,
            created_at=NOW,
            updated_at=NOW,
            last_login_at=NOW,
        )
        user = User(
            username="lihao",
            display_name="lihao",
            password_hash="hash-lihao",
            is_admin=False,
            is_active=True,
            must_change_password=False,
            created_at=NOW,
            updated_at=NOW,
        )
        session.add_all([admin, user])
        session.flush()
        session.add_all(
            [
                UserPreference(
                    user_id=admin.id, refresh_interval_ms=2000, sort="default"
                ),
                UserPreference(
                    user_id=user.id, refresh_interval_ms=3000, sort="pct_desc"
                ),
                WatchlistItem(
                    user_id=admin.id, code="sh600519", position=0, created_at=NOW
                ),
                WatchlistItem(
                    user_id=admin.id, code="sz000001", position=1, created_at=NOW
                ),
                WatchlistItem(
                    user_id=user.id, code="bj830799", position=0, created_at=NOW
                ),
                AuthSession(
                    token_hash="a" * 64,
                    user_id=admin.id,
                    created_at=NOW,
                    expires_at=NOW + datetime.timedelta(days=7),
                    last_seen_at=NOW,
                ),
            ]
        )
        session.commit()
    engine.dispose()


def _count(path, model) -> int:
    engine = create_engine(_url(path))
    with Session(engine) as session:
        value = int(session.scalar(select(func.count()).select_from(model)) or 0)
    engine.dispose()
    return value


def test_migrate_preserves_users_watchlists_and_sessions(tmp_path):
    source = tmp_path / "source.db"
    target = tmp_path / "target.db"
    _seed(source)
    Base.metadata.create_all(create_engine(_url(target)))

    summary = migrate(source, _url(target))

    assert summary == {
        "users": 2,
        "user_preferences": 2,
        "watchlist_items": 3,
        "auth_sessions": 1,
    }
    assert _count(target, User) == 2
    assert _count(target, WatchlistItem) == 3
    assert _count(target, AuthSession) == 1

    engine = create_engine(_url(target))
    with Session(engine) as session:
        admin = session.scalar(select(User).where(User.username == "admin"))
        lihao = session.scalar(select(User).where(User.username == "lihao"))
        assert admin is not None and admin.id == 1 and admin.is_admin is True
        assert admin.password_hash == "hash-admin"
        assert lihao is not None and lihao.id == 2 and lihao.is_admin is False
        prefs = session.scalar(
            select(UserPreference).where(UserPreference.user_id == lihao.id)
        )
        assert prefs is not None and prefs.sort == "pct_desc"
        codes = [
            row.code
            for row in session.scalars(
                select(WatchlistItem)
                .where(WatchlistItem.user_id == admin.id)
                .order_by(WatchlistItem.position)
            )
        ]
        assert codes == ["sh600519", "sz000001"]
        auth = session.scalar(select(AuthSession))
        assert auth is not None and auth.token_hash == "a" * 64
        assert auth.expires_at == NOW + datetime.timedelta(days=7)
    engine.dispose()


def test_migrate_refuses_non_empty_target_without_replace(tmp_path):
    source = tmp_path / "source.db"
    target = tmp_path / "target.db"
    _seed(source)
    Base.metadata.create_all(create_engine(_url(target)))
    migrate(source, _url(target))

    with pytest.raises(RuntimeError, match="已有 2 个用户"):
        migrate(source, _url(target))

    summary = migrate(source, _url(target), replace=True)
    assert summary["users"] == 2
    assert _count(target, WatchlistItem) == 3


def test_migrate_can_skip_sessions(tmp_path):
    source = tmp_path / "source.db"
    target = tmp_path / "target.db"
    _seed(source)
    Base.metadata.create_all(create_engine(_url(target)))

    summary = migrate(source, _url(target), skip_sessions=True)
    assert summary["auth_sessions"] == 0
    assert _count(target, AuthSession) == 0
    assert _count(target, User) == 2


def test_migrate_requires_target_schema(tmp_path):
    source = tmp_path / "source.db"
    target = tmp_path / "empty.db"
    _seed(source)
    create_engine(_url(target)).dispose()

    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        migrate(source, _url(target))
