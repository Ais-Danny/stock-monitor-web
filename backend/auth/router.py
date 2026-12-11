"""登录 / 登出 / 当前用户 / 改密接口。"""

from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import repositories
from ..db.models import User
from ..timeutil import now_utc
from .dependencies import get_current_user, get_db
from .rate_limit import login_limiter
from .security import (
    hash_password,
    hash_token,
    new_session_token,
    validate_new_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginBody(BaseModel):
    username: str
    password: str


class ChangePasswordBody(BaseModel):
    current_password: str
    new_password: str


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "is_admin": bool(user.is_admin),
        "is_active": bool(user.is_active),
        "must_change_password": bool(user.must_change_password),
    }


def _set_cookie(response: Response, request: Request, raw_token: str) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        key=settings.cookie_name,
        value=raw_token,
        max_age=settings.session_ttl_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def _clear_cookie(response: Response, request: Request) -> None:
    settings = request.app.state.settings
    response.delete_cookie(key=settings.cookie_name, path="/")


@router.post("/login")
def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else ""
    username = body.username.strip().lower()
    rate_key = f"{ip}:{username}"
    retry_after = login_limiter.retry_after(rate_key)
    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="登录失败次数过多，请稍后重试",
            headers={"Retry-After": str(retry_after)},
        )

    user = repositories.get_user_by_username(db, username)
    if user is None or not user.is_active or not verify_password(
        body.password, user.password_hash
    ):
        login_limiter.record_failure(rate_key)
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    raw_token, token_hash = new_session_token()
    expires_at = now_utc() + datetime.timedelta(
        days=request.app.state.settings.session_ttl_days
    )
    repositories.create_session(db, user.id, token_hash, expires_at)
    repositories.update_last_login(db, user.id)
    login_limiter.reset(rate_key)
    _set_cookie(response, request, raw_token)

    hub = getattr(request.app.state, "quote_hub", None)
    if hub is not None:
        hub.mark_active(
            user.id,
            lambda: repositories.list_watchlist_codes(db, user.id),
        )
    return {"user": user_to_dict(user)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    raw_token = request.cookies.get(request.app.state.settings.cookie_name)
    if raw_token:
        token_hash = hash_token(raw_token)
        auth_session = repositories.get_session_by_hash(db, token_hash)
        if auth_session is not None:
            repositories.delete_session_by_hash(db, token_hash)
            hub = getattr(request.app.state, "quote_hub", None)
            if hub is not None:
                hub.remove_user(auth_session.user_id)
    _clear_cookie(response, request)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": user_to_dict(user)}


@router.post("/change-password")
def change_password(
    body: ChangePasswordBody,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")
    error = validate_new_password(body.new_password)
    if error:
        raise HTTPException(status_code=400, detail=error)
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.updated_at = now_utc()
    db.commit()
    db.refresh(user)
    # 回收除当前会话外的其他会话
    current_hash = getattr(request.state, "session_hash", None)
    repositories.delete_user_sessions(db, user.id, keep_token_hash=current_hash)
    return {"user": user_to_dict(user)}
