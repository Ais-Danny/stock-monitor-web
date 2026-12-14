"""行情、指数、涨速榜、搜索接口（共享缓存）。"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from ..auth.dependencies import get_db, get_ready_user
from ..db import repositories
from ..db.models import User
from ..services import stock_service
from ..services.cache import TTLCache, UpstreamError
from ..services.common import INDICES
from ..services.ranking_service import RankingService
from ..services.search_service import search_stocks
from ..timeutil import trading_ttl
from ..validation import normalize_codes

router = APIRouter(prefix="/api", tags=["market"])

_ranking_cache = TTLCache(maxsize=8)
_search_cache = TTLCache(maxsize=200)


def _set_cache_header(response: Response, status: str) -> None:
    response.headers["X-Cache"] = status


@router.get("/quotes")
def get_quotes(
    request: Request,
    response: Response,
    codes: str = Query("", description="额外代码（梯队/详情），自选与指数自动包含"),
    force: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_ready_user),
):
    extras = normalize_codes(codes)
    hub = getattr(request.app.state, "quote_hub", None)
    watchlist = (
        hub.get_watchlist(user.id)
        if hub is not None
        else repositories.list_watchlist_codes(db, user.id)
    )
    if watchlist is None:
        watchlist = repositories.list_watchlist_codes(db, user.id)
    requested = list(dict.fromkeys([*watchlist, *INDICES, *extras]))

    if hub is None:
        quotes = stock_service.fetch_stocks(requested)
        _set_cache_header(response, "MISS")
        return {
            "quotes": quotes,
            "ts": time.time(),
            "age_ms": 0,
            "stale": False,
            "missing": [],
        }

    if extras:
        hub.register_transient(user.id, extras)
    result = hub.get_quotes(requested, force=force)
    _set_cache_header(
        response, "STALE" if result.stale else ("HIT" if result.hit else "MISS")
    )
    return {
        "quotes": result.quotes,
        "ts": result.ts,
        "age_ms": result.age_ms,
        "stale": result.stale,
        "missing": result.missing,
    }


@router.get("/indices")
def get_indices(
    request: Request,
    response: Response,
    user: User = Depends(get_ready_user),
):
    hub = getattr(request.app.state, "quote_hub", None)
    if hub is None:
        quotes = stock_service.fetch_stocks(INDICES)
        _set_cache_header(response, "MISS")
        return {"quotes": quotes, "ts": time.time()}
    result = hub.get_quotes(INDICES)
    _set_cache_header(
        response, "STALE" if result.stale else ("HIT" if result.hit else "MISS")
    )
    return {
        "quotes": result.quotes,
        "ts": result.ts,
        "age_ms": result.age_ms,
        "stale": result.stale,
    }


@router.get("/ranking")
def ranking(
    response: Response,
    limit: int = 60,
    user: User = Depends(get_ready_user),
):
    limit = max(5, min(int(limit), 200))
    ttl = trading_ttl(5.0, 60.0)

    def load():
        rows = RankingService.fetch_speed_rank(limit)
        if rows is None:
            # 上游失败抛错走 stale 缓存；旧逻辑把 [] 当有效结果缓存，
            # 首次加载失败时页面直接闪「接口异常」且要等 TTL 过期。
            raise UpstreamError("涨速榜上游失败")
        return rows

    try:
        result = _ranking_cache.get_or_load(
            ("ranking", limit), ttl, load, stale_ok=True
        )
    except UpstreamError:
        _set_cache_header(response, "MISS")
        return {"rows": [], "ok": False}
    _set_cache_header(response, result.status)
    return {"rows": result.value, "ok": True}


@router.get("/search")
def search(
    response: Response,
    q: str = Query("", min_length=0),
    user: User = Depends(get_ready_user),
):
    keyword = (q or "").strip()
    if not keyword:
        return {"results": []}
    key = keyword.lower()[:80]
    ttl = trading_ttl(60.0, 300.0)

    def load():
        rows = search_stocks(keyword)
        if not rows:
            # 空结果不进缓存：上游瞬时失败时旧逻辑会把 [] 缓存 60~300 秒，
            # 期间搜什么都无结果。抛错走 stale，无旧缓存则返回空。
            raise UpstreamError("搜索无结果或上游失败")
        return rows

    try:
        result = _search_cache.get_or_load(key, ttl, load, stale_ok=True)
    except UpstreamError:
        _set_cache_header(response, "MISS")
        return {"results": []}
    _set_cache_header(response, result.status)
    return {"results": result.value}
