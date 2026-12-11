"""每用户自选与偏好接口。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth.dependencies import get_db, get_ready_user
from ..db import repositories
from ..db.models import User
from ..validation import normalize_code, normalize_codes

router = APIRouter(prefix="/api/config", tags=["config"])


class WatchlistPatch(BaseModel):
    stock_list: Optional[list[str]] = None
    refresh_interval_ms: Optional[int] = None
    sort: Optional[str] = None


class CodeBody(BaseModel):
    code: str


class ReorderBody(BaseModel):
    codes: list[str]


def _config(db: Session, user_id: int) -> dict:
    return repositories.config_payload(db, user_id)


def _hub(request: Request):
    return getattr(request.app.state, "quote_hub", None)


@router.get("")
def get_config(
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    return _config(db, user.id)


@router.put("")
def put_config(
    patch: WatchlistPatch,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    if patch.stock_list is not None:
        raw = [str(c) for c in patch.stock_list]
        normalized = normalize_codes(raw)
        if len(normalized) != len({c for c in raw}):
            raise HTTPException(status_code=400, detail="自选列表包含无效代码")
        codes = repositories.replace_watchlist(db, user.id, normalized)
        hub = _hub(request)
        if hub is not None:
            hub.update_watchlist(user.id, codes)
    repositories.upsert_preferences(
        db,
        user.id,
        refresh_interval_ms=patch.refresh_interval_ms,
        sort=patch.sort,
    )
    return _config(db, user.id)


@router.post("/add")
def add_stock(
    body: CodeBody,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    code = normalize_code(body.code)
    if not code:
        raise HTTPException(status_code=400, detail="无效的股票代码")
    added = repositories.add_watchlist_code(db, user.id, code)
    codes = repositories.list_watchlist_codes(db, user.id)
    hub = _hub(request)
    if hub is not None:
        hub.update_watchlist(user.id, codes)
    return {
        "added": added,
        "config": _config(db, user.id),
        "message": "" if added else "已在自选中",
    }


@router.post("/remove")
def remove_stock(
    body: CodeBody,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    code = normalize_code(body.code)
    removed = repositories.remove_watchlist_code(db, user.id, code or body.code)
    codes = repositories.list_watchlist_codes(db, user.id)
    hub = _hub(request)
    if hub is not None:
        hub.update_watchlist(user.id, codes)
    return {"removed": removed, "config": _config(db, user.id)}


@router.post("/reorder")
def reorder_stocks(
    body: ReorderBody,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    codes = normalize_codes(body.codes)
    try:
        codes = repositories.reorder_watchlist(db, user.id, codes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    hub = _hub(request)
    if hub is not None:
        hub.update_watchlist(user.id, codes)
    return _config(db, user.id)
