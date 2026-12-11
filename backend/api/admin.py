"""管理员用户管理接口。"""

from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth.dependencies import get_admin_user, get_db
from ..auth.security import hash_password, validate_new_password
from ..db import repositories
from ..db.models import User
from ..timeutil import now_utc

router = APIRouter(prefix="/api/admin", tags=["admin"])

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


class CreateUserBody(BaseModel):
    username: str
    password: str
    display_name: str = ""
    is_admin: bool = False
    force_change: bool = True


class UpdateUserBody(BaseModel):
    display_name: Optional[str] = None
    is_admin: Optional[bool] = None
    is_active: Optional[bool] = None


class ResetPasswordBody(BaseModel):
    password: str


def _admin_user_dict(db: Session, user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "is_admin": bool(user.is_admin),
        "is_active": bool(user.is_active),
        "must_change_password": bool(user.must_change_password),
        "watchlist_count": repositories.watchlist_count(db, user.id),
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
    }


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return {"users": repositories.list_users_with_counts(db)}


@router.post("/users")
def create_user(
    body: CreateUserBody,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    username = body.username.strip().lower()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="用户名需为 3-32 位字母、数字、下划线或连字符")
    error = validate_new_password(body.password)
    if error:
        raise HTTPException(status_code=400, detail=error)
    try:
        user = repositories.create_user(
            db,
            username=username,
            password_hash=hash_password(body.password),
            display_name=body.display_name,
            is_admin=body.is_admin,
            must_change_password=body.force_change,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(user)
    return {"user": _admin_user_dict(db, user)}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    body: UpdateUserBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    target = repositories.get_user(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if target.id == admin.id:
        if body.is_active is False:
            raise HTTPException(status_code=400, detail="不能禁用当前登录的管理员")
        if body.is_admin is False:
            raise HTTPException(status_code=400, detail="不能取消自己的管理员权限")
    if target.is_admin and (
        body.is_active is False or body.is_admin is False
    ):
        if repositories.count_active_admins(db, exclude_user_id=target.id) < 1:
            raise HTTPException(status_code=400, detail="不能禁用或降级最后一个管理员")

    if body.display_name is not None:
        target.display_name = body.display_name.strip()
    if body.is_admin is not None:
        target.is_admin = body.is_admin
    if body.is_active is not None:
        target.is_active = body.is_active
    target.updated_at = now_utc()
    db.commit()
    db.refresh(target)

    if body.is_active is False:
        repositories.delete_user_sessions(db, target.id)
        hub = getattr(request.app.state, "quote_hub", None)
        if hub is not None:
            hub.remove_user(target.id)
    return {"user": _admin_user_dict(db, target)}


@router.post("/users/{user_id}/reset-password")
def reset_password(
    user_id: int,
    body: ResetPasswordBody,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    target = repositories.get_user(db, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    error = validate_new_password(body.password)
    if error:
        raise HTTPException(status_code=400, detail=error)
    target.password_hash = hash_password(body.password)
    target.must_change_password = True
    target.updated_at = now_utc()
    repositories.delete_user_sessions(db, target.id)
    db.commit()
    db.refresh(target)
    hub = getattr(request.app.state, "quote_hub", None)
    if hub is not None:
        hub.remove_user(target.id)
    return {"user": _admin_user_dict(db, target)}
