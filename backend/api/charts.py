"""分时、K 线、逐笔接口（服务端 TTL 缓存 + 单飞）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..auth.dependencies import get_db, get_ready_user
from ..db.models import User
from ..services.cache import TTLCache, UpstreamError
from ..services.chart_service import ChartService
from ..services.kline_service import KlineService
from ..services.trade_service import TradeService
from ..timeutil import trading_ttl
from ..validation import normalize_code

router = APIRouter(prefix="/api", tags=["charts"])

_minute_cache = TTLCache(maxsize=500)
_kline_cache = TTLCache(maxsize=1000)
_trades_cache = TTLCache(maxsize=500)


def _set_cache_header(response: Response, status: str) -> None:
    response.headers["X-Cache"] = status


@router.get("/minute")
def minute(
    code: str,
    response: Response,
    user: User = Depends(get_ready_user),
):
    normalized = normalize_code(code)
    if not normalized:
        raise HTTPException(status_code=400, detail="无效的股票代码")
    ttl = trading_ttl(3.0, 60.0)
    result = _minute_cache.get_or_load(
        normalized,
        ttl,
        lambda: ChartService.fetch_minute_data(normalized),
        stale_ok=True,
    )
    _set_cache_header(response, result.status)
    return {"code": normalized, "points": result.value, "stale": result.status == "STALE"}


@router.get("/kline")
def kline(
    code: str,
    response: Response,
    period: str = "day",
    limit: int = 240,
    user: User = Depends(get_ready_user),
):
    normalized = normalize_code(code)
    if not normalized:
        raise HTTPException(status_code=400, detail="无效的股票代码")
    if period not in ("day", "min1", "min5"):
        raise HTTPException(status_code=400, detail="period 仅支持 day/min1/min5")
    limit = max(20, min(int(limit), 1000))
    if period == "day":
        ttl = trading_ttl(60.0, 300.0)
    else:
        ttl = trading_ttl(30.0, 300.0)
    result = _kline_cache.get_or_load(
        (normalized, period, limit),
        ttl,
        lambda: KlineService.fetch_kline(normalized, period, limit),
        stale_ok=True,
    )
    _set_cache_header(response, result.status)
    return {
        "code": normalized,
        "period": period,
        "bars": result.value,
        "stale": result.status == "STALE",
    }


@router.get("/trades")
def trades(
    code: str,
    response: Response,
    limit: int = 10,
    user: User = Depends(get_ready_user),
):
    normalized = normalize_code(code)
    if not normalized:
        raise HTTPException(status_code=400, detail="无效的股票代码")
    limit = max(1, min(int(limit), 50))
    ttl = trading_ttl(3.0, 60.0)

    def load():
        data = TradeService.fetch_trades(normalized, limit)
        if data is None:
            raise UpstreamError("逐笔请求失败")
        return data

    try:
        result = _trades_cache.get_or_load(
            (normalized, limit), ttl, load, stale_ok=True
        )
    except UpstreamError:
        _set_cache_header(response, "MISS")
        return {"code": normalized, "trades": None, "ok": False}
    _set_cache_header(response, result.status)
    return {
        "code": normalized,
        "trades": result.value,
        "ok": True,
        "stale": result.status == "STALE",
    }
