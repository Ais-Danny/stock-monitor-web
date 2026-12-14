"""每用户自选与偏好接口。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth.dependencies import get_db, get_ready_user
from ..db import repositories
from ..db.models import User
from ..services import ths_service
from ..services.ths_service import ThsError
from ..validation import normalize_code, normalize_codes, normalize_import_code

router = APIRouter(prefix="/api/config", tags=["config"])


class ThsSyncBody(BaseModel):
    username: str = ""
    password: str = ""


class ImportBody(BaseModel):
    codes: list[str]
    mode: str = "append"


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


def _ths_store(request: Request) -> ths_service.ThsSessionStore:
    store = getattr(request.app.state, "ths_sessions", None)
    if store is None:
        store = ths_service.ThsSessionStore()
        request.app.state.ths_sessions = store
    return store


def _ths_limiter(request: Request) -> ths_service.ThsRateLimiter:
    limiter = getattr(request.app.state, "ths_limiter", None)
    if limiter is None:
        limiter = ths_service.ThsRateLimiter()
        request.app.state.ths_limiter = limiter
    return limiter


@router.post("/import/ths")
def sync_ths_watchlist(
    body: ThsSyncBody,
    request: Request,
    user: User = Depends(get_ready_user),
):
    username = body.username.strip()
    password = body.password
    has_credentials = bool(username or password)
    if has_credentials and not (username and password):
        raise HTTPException(status_code=400, detail="请同时填写同花顺账号和密码")

    store = _ths_store(request)
    limiter = _ths_limiter(request)

    cached = False
    if has_credentials:
        limiter.check_sync(user.id)
        limiter.check_login(user.id)
        try:
            cookies = ths_service.login(username, password)
        except ThsError as exc:
            limiter.record_failure(user.id)
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        limiter.reset_failures(user.id)
        store.set(user.id, cookies)
    else:
        cookies = store.get(user.id)
        cached = cookies is not None
        if not cookies:
            raise HTTPException(
                status_code=400,
                detail="请输入同花顺账号和密码；登录缓存 24 小时后需重新登录",
            )
        limiter.check_sync(user.id)

    try:
        codes, skipped = ths_service.fetch_self_stocks(cookies)
    except ThsError as exc:
        if isinstance(exc, ths_service.ThsAuthError):
            store.clear(user.id)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    if not codes:
        raise HTTPException(status_code=400, detail="未获取到同花顺自选，请确认账号下已有自选股")
    return {
        "codes": codes,
        "count": len(codes),
        "skipped": skipped,
        "cached": cached,
    }


@router.post("/import")
def import_watchlist(
    body: ImportBody,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    mode = body.mode if body.mode in ("append", "replace") else ""
    if not mode:
        raise HTTPException(status_code=400, detail="导入模式仅支持 append 或 replace")
    if len(body.codes) > 5000:
        raise HTTPException(status_code=400, detail="单次最多导入 5000 条记录")

    codes: list[str] = []
    invalid = 0
    for raw in body.codes:
        code = normalize_import_code(str(raw))
        if not code:
            invalid += 1
            continue
        if code not in codes:
            codes.append(code)
    if not codes:
        raise HTTPException(status_code=400, detail="没有有效的股票代码")
    if len(codes) > 1000:
        raise HTTPException(status_code=400, detail="单次最多导入 1000 只股票")

    existing = repositories.list_watchlist_codes(db, user.id)
    if mode == "append":
        added = [code for code in codes if code not in existing]
        final = existing + added
        imported = len(added)
        skipped = len(codes) - len(added)
    else:
        final = codes
        imported = len(codes)
        skipped = 0

    final = repositories.replace_watchlist(db, user.id, final)
    hub = _hub(request)
    if hub is not None:
        hub.update_watchlist(user.id, final)
    return {
        "config": _config(db, user.id),
        "mode": mode,
        "imported": imported,
        "skipped": skipped,
        "invalid": invalid,
        "total": len(final),
    }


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
        # normalize_codes 默认 limit=200 会静默截断：自选超过 200 只时
        # 旧逻辑误报「包含无效代码」且整表保存失败。放宽到导入上限 1000，
        # 并按归一化后的去重集合校验（sh600519 与 600519 视为同一只）。
        normalized = normalize_codes(raw, limit=1000)
        if len(raw) > 1000:
            raise HTTPException(status_code=400, detail="自选最多 1000 只")
        if any(normalize_code(c) is None for c in raw):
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
    codes = normalize_codes(body.codes, limit=1000)
    try:
        codes = repositories.reorder_watchlist(db, user.id, codes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    hub = _hub(request)
    if hub is not None:
        hub.update_watchlist(user.id, codes)
    return _config(db, user.id)
