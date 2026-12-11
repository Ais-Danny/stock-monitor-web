"""FastAPI 认证依赖。"""

from __future__ import annotations

from typing import Iterator, Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..db import repositories
from ..db.base import Database
from ..db.models import User
from ..timeutil import now_utc
from .security import hash_token


def get_db(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.db
    with database.session() as session:
        yield session


def _unauthorized(detail: str = "未登录或会话已过期") -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Cookie"},
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    settings = request.app.state.settings
    raw_token = request.cookies.get(settings.cookie_name)
    if not raw_token:
        raise _unauthorized()
    token_hash = hash_token(raw_token)
    auth_session = repositories.get_session_by_hash(db, token_hash)
    if auth_session is None:
        raise _unauthorized()
    if auth_session.expires_at <= now_utc():
        repositories.delete_session_by_hash(db, token_hash)
        raise _unauthorized()
    user = repositories.get_user(db, auth_session.user_id)
    if user is None or not user.is_active:
        repositories.delete_session_by_hash(db, token_hash)
        raise _unauthorized()

    request.state.user = user
    request.state.session_hash = token_hash

    hub = getattr(request.app.state, "quote_hub", None)
    if hub is not None:
        hub.mark_active(
            user.id,
            lambda: repositories.list_watchlist_codes(db, user.id),
        )
    return user


def get_ready_user(user: User = Depends(get_current_user)) -> User:
    if user.must_change_password:
        raise HTTPException(
            status_code=403,
            detail="password_change_required",
            headers={"X-Password-Change-Required": "1"},
        )
    return user


def get_admin_user(user: User = Depends(get_ready_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
