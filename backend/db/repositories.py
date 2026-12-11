"""数据库仓储：所有用户维度数据只通过这里访问。"""

from __future__ import annotations

import datetime
from typing import Iterable, List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config_store import NEW_USER_STOCKS
from ..timeutil import now_utc
from .models import AuthSession, User, UserPreference, WatchlistItem

VALID_SORTS = ("default", "pct_desc", "volr_desc", "dist_asc")


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    return db.scalar(select(User).where(User.username == username.strip().lower()))


def count_users(db: Session) -> int:
    return int(db.scalar(select(func.count(User.id))) or 0)


def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.get(User, user_id)


def list_watchlist_codes(db: Session, user_id: int) -> List[str]:
    rows = db.scalars(
        select(WatchlistItem)
        .where(WatchlistItem.user_id == user_id)
        .order_by(WatchlistItem.position, WatchlistItem.id)
    ).all()
    return [row.code for row in rows]


def watchlist_count(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count(WatchlistItem.id)).where(
                WatchlistItem.user_id == user_id
            )
        )
        or 0
    )


def get_preferences(db: Session, user_id: int) -> UserPreference:
    pref = db.get(UserPreference, user_id)
    if pref is None:
        pref = UserPreference(
            user_id=user_id, refresh_interval_ms=2000, sort="default"
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def upsert_preferences(
    db: Session,
    user_id: int,
    refresh_interval_ms: Optional[int] = None,
    sort: Optional[str] = None,
) -> UserPreference:
    pref = get_preferences(db, user_id)
    if refresh_interval_ms is not None:
        pref.refresh_interval_ms = max(500, min(int(refresh_interval_ms), 60000))
    if sort in VALID_SORTS:
        pref.sort = sort
    db.commit()
    db.refresh(pref)
    return pref


def config_payload(db: Session, user_id: int) -> dict:
    pref = get_preferences(db, user_id)
    return {
        "model": "multi-user",
        "stock_list": list_watchlist_codes(db, user_id),
        "refresh_interval_ms": pref.refresh_interval_ms,
        "sort": pref.sort,
    }


def _add_watchlist_rows(
    db: Session, user_id: int, codes: Iterable[str], start: int = 0
) -> None:
    seen: set[str] = set()
    position = start
    for code in codes:
        if not code or code in seen:
            continue
        seen.add(code)
        db.add(
            WatchlistItem(
                user_id=user_id, code=code, position=position, created_at=now_utc()
            )
        )
        position += 1


def create_user(
    db: Session,
    username: str,
    password_hash: str,
    display_name: str = "",
    is_admin: bool = False,
    must_change_password: bool = True,
    watchlist: Optional[List[str]] = None,
    refresh_interval_ms: int = 2000,
    sort: str = "default",
) -> User:
    username = username.strip().lower()
    if get_user_by_username(db, username) is not None:
        raise ValueError("用户名已存在")
    user = User(
        username=username,
        display_name=(display_name or "").strip(),
        password_hash=password_hash,
        is_admin=is_admin,
        is_active=True,
        must_change_password=must_change_password,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    try:
        db.add(user)
        db.flush()
        _add_watchlist_rows(
            db, user.id, watchlist if watchlist is not None else NEW_USER_STOCKS
        )
        db.add(
            UserPreference(
                user_id=user.id,
                refresh_interval_ms=max(500, int(refresh_interval_ms)),
                sort=sort if sort in VALID_SORTS else "default",
            )
        )
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("用户名已存在") from exc


def list_users_with_counts(db: Session) -> List[dict]:
    stmt = (
        select(User, func.count(WatchlistItem.id))
        .outerjoin(WatchlistItem, WatchlistItem.user_id == User.id)
        .group_by(User.id)
        .order_by(User.id)
    )
    rows = db.execute(stmt).all()
    result: List[dict] = []
    for user, count in rows:
        result.append(
            {
                "id": user.id,
                "username": user.username,
                "display_name": user.display_name,
                "is_admin": bool(user.is_admin),
                "is_active": bool(user.is_active),
                "must_change_password": bool(user.must_change_password),
                "watchlist_count": int(count or 0),
                "created_at": user.created_at,
                "last_login_at": user.last_login_at,
            }
        )
    return result


def count_active_admins(db: Session, exclude_user_id: Optional[int] = None) -> int:
    stmt = select(func.count(User.id)).where(
        User.is_admin.is_(True), User.is_active.is_(True)
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return int(db.scalar(stmt) or 0)


def replace_watchlist(db: Session, user_id: int, codes: Iterable[str]) -> List[str]:
    unique: List[str] = []
    for code in codes:
        if code and code not in unique:
            unique.append(code)
    db.execute(delete(WatchlistItem).where(WatchlistItem.user_id == user_id))
    _add_watchlist_rows(db, user_id, unique)
    db.commit()
    return unique


def add_watchlist_code(db: Session, user_id: int, code: str) -> bool:
    exists = db.scalar(
        select(WatchlistItem.id).where(
            WatchlistItem.user_id == user_id, WatchlistItem.code == code
        )
    )
    if exists is not None:
        return False
    max_pos = db.scalar(
        select(func.max(WatchlistItem.position)).where(
            WatchlistItem.user_id == user_id
        )
    )
    db.add(
        WatchlistItem(
            user_id=user_id,
            code=code,
            position=int(max_pos or 0) + 1,
            created_at=now_utc(),
        )
    )
    db.commit()
    return True


def remove_watchlist_code(db: Session, user_id: int, code: str) -> bool:
    result = db.execute(
        delete(WatchlistItem).where(
            WatchlistItem.user_id == user_id, WatchlistItem.code == code
        )
    )
    db.commit()
    return bool(result.rowcount)


def reorder_watchlist(db: Session, user_id: int, codes: List[str]) -> List[str]:
    unique: List[str] = []
    for code in codes:
        if code and code not in unique:
            unique.append(code)
    current = list_watchlist_codes(db, user_id)
    if set(unique) != set(current):
        raise ValueError("排序列表与当前自选不一致")
    rows = db.scalars(
        select(WatchlistItem).where(WatchlistItem.user_id == user_id)
    ).all()
    by_code = {row.code: row for row in rows}
    for position, code in enumerate(unique):
        by_code[code].position = position
    db.commit()
    return unique


# ── 会话 ──

def create_session(
    db: Session, user_id: int, token_hash: str, expires_at: datetime.datetime
) -> AuthSession:
    session = AuthSession(
        user_id=user_id,
        token_hash=token_hash,
        created_at=now_utc(),
        expires_at=expires_at,
        last_seen_at=now_utc(),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session_by_hash(db: Session, token_hash: str) -> Optional[AuthSession]:
    return db.scalar(
        select(AuthSession).where(AuthSession.token_hash == token_hash)
    )


def delete_session_by_hash(db: Session, token_hash: str) -> None:
    db.execute(
        delete(AuthSession).where(AuthSession.token_hash == token_hash)
    )
    db.commit()


def delete_user_sessions(
    db: Session, user_id: int, keep_token_hash: Optional[str] = None
) -> None:
    stmt = delete(AuthSession).where(AuthSession.user_id == user_id)
    if keep_token_hash:
        stmt = stmt.where(AuthSession.token_hash != keep_token_hash)
    db.execute(stmt)
    db.commit()


def update_last_login(db: Session, user_id: int) -> None:
    user = db.get(User, user_id)
    if user:
        user.last_login_at = now_utc()
        db.commit()
