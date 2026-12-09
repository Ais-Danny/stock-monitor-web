"""A 股监控 Web 后端入口。

启动：
    python -m backend.app
或：
    uvicorn backend.app:app --host 0.0.0.0 --port 8000

默认监听 0.0.0.0，同一局域网内的手机可直接访问；仅本机使用可改为 127.0.0.1。
开发时前端 Vite 运行在 5173，通过 /api 代理到本服务。
生产时先 `npm run build`，本服务会直接托管 frontend/dist。
"""

from __future__ import annotations

import re
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config_store
from .paths import FRONTEND_DIST, ensure_dirs
from .services.chart_service import ChartService
from .services.common import plain_code, to_prefixed
from .services.kline_service import KlineService
from .services.ranking_service import RankingService
from .services.search_service import search_stocks
from .services.stock_service import fetch_stocks
from .services.trade_service import TradeService
from .services.zt_service import (
    ZtService,
    build_trend,
    compute_emotion,
    snapshot_stats,
    snapshot_to_dict,
)

ensure_dirs()

app = FastAPI(title="A 股监控 Web", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_CODE_RE = re.compile(r"^(sh|sz|bj)?\d{6}$")
_INDICES = ["sh000001", "sz399001", "sz399006", "sh000688"]


class WatchlistPatch(BaseModel):
    stock_list: Optional[list[str]] = None
    refresh_interval_ms: Optional[int] = None
    sort: Optional[str] = None


class CodeBody(BaseModel):
    code: str


class ReorderBody(BaseModel):
    codes: list[str]


def _normalize_codes(raw: str, limit: int = 200) -> list[str]:
    codes: list[str] = []
    for part in (raw or "").split(","):
        c = part.strip()
        if c and _CODE_RE.match(c):
            c = to_prefixed(c)
            if c not in codes:
                codes.append(c)
        if len(codes) >= limit:
            break
    return codes


# ── 配置 / 自选 ──

@app.get("/api/config")
def get_config():
    return config_store.load_config()


@app.put("/api/config")
def put_config(patch: WatchlistPatch):
    return config_store.update_config(patch.model_dump(exclude_none=True))


@app.post("/api/config/add")
def add_stock(body: CodeBody):
    code = to_prefixed(body.code)
    if not _CODE_RE.match(code):
        raise HTTPException(status_code=400, detail="无效的股票代码")
    data = config_store.load_config()
    if code in data["stock_list"]:
        return {"added": False, "config": data, "message": "已在自选中"}
    data["stock_list"].append(code)
    return {
        "added": True,
        "config": config_store.update_config({"stock_list": data["stock_list"]}),
    }


@app.post("/api/config/remove")
def remove_stock(body: CodeBody):
    code = to_prefixed(body.code)
    data = config_store.load_config()
    codes = [c for c in data["stock_list"] if to_prefixed(c) != code]
    return {
        "removed": len(codes) != len(data["stock_list"]),
        "config": config_store.update_config({"stock_list": codes}),
    }


@app.post("/api/config/reorder")
def reorder_stocks(body: ReorderBody):
    return config_store.update_config({"stock_list": body.codes})


# ── 行情 ──

@app.get("/api/quotes")
def get_quotes(codes: str = Query("", description="逗号分隔，支持带/不带前缀")):
    parsed = _normalize_codes(codes)
    return {"quotes": fetch_stocks(parsed), "ts": __import__("time").time()}


@app.get("/api/indices")
def get_indices():
    return {"quotes": fetch_stocks(_INDICES), "ts": __import__("time").time()}


# ── 搜索 ──

@app.get("/api/search")
def search(q: str = Query("", min_length=0)):
    return {"results": search_stocks(q)}


# ── 连板梯队 ──

@app.get("/api/zt/snapshot")
def zt_snapshot(force: bool = False):
    snap = ZtService.fetch_snapshot(force=force)
    if snap is None:
        return {"snapshot": None, "error": "未获取到涨停数据"}
    return {"snapshot": snapshot_to_dict(snap)}


@app.get("/api/zt/emotion")
def zt_emotion(date: str = ""):
    if not date:
        snap = ZtService.fetch_snapshot()
        if snap is None:
            return {"emotion": None}
        date = snap.qdate
    return {"emotion": compute_emotion(date)}


@app.get("/api/zt/previous")
def zt_previous(date: str):
    if not re.match(r"^\d{8}$", date):
        raise HTTPException(status_code=400, detail="date 需为 YYYYMMDD")
    snap = ZtService.fetch_previous_snapshot(date)
    if snap is None:
        return {"snapshot": None}
    return {"snapshot": snapshot_to_dict(snap)}


@app.get("/api/zt/history/dates")
def zt_history_dates():
    return {"dates": ZtService.list_cached_dates()}


@app.get("/api/zt/history/{qdate}")
def zt_history(qdate: str):
    if not re.match(r"^\d{8}$", qdate):
        raise HTTPException(status_code=400, detail="日期格式 YYYYMMDD")
    snap = ZtService.load_snapshot_for(qdate)
    if snap is None:
        raise HTTPException(status_code=404, detail="该交易日无缓存或超出历史范围")
    return {"snapshot": snapshot_to_dict(snap)}


@app.get("/api/zt/trend")
def zt_trend():
    return {"trend": build_trend()}


# ── 个股图表 ──

@app.get("/api/minute")
def minute(code: str):
    code = to_prefixed(code)
    return {"code": code, "points": ChartService.fetch_minute_data(code)}


@app.get("/api/kline")
def kline(code: str, period: str = "day", limit: int = 240):
    code = to_prefixed(code)
    if period not in ("day", "min1", "min5"):
        raise HTTPException(status_code=400, detail="period 仅支持 day/min1/min5")
    limit = max(20, min(int(limit), 1000))
    return {"code": code, "period": period, "bars": KlineService.fetch_kline(code, period, limit)}


@app.get("/api/trades")
def trades(code: str, limit: int = 10):
    code = to_prefixed(code)
    limit = max(1, min(int(limit), 50))
    data = TradeService.fetch_trades(code, limit)
    # None 表示请求失败：保留前端旧数据
    return {"code": code, "trades": data, "ok": data is not None}


# ── 市场异动 ──

@app.get("/api/ranking")
def ranking(limit: int = 60):
    return {"rows": RankingService.fetch_speed_rank(max(5, min(limit, 200)))}


# ── 基础信息 ──

@app.get("/api/health")
def health():
    cfg = config_store.load_config()
    return {
        "ok": True,
        "watchlist": len(cfg["stock_list"]),
        "refresh_interval_ms": cfg["refresh_interval_ms"],
    }


# ── 静态前端（生产构建后） ──

if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
else:
    @app.get("/")
    def dev_hint():
        return {
            "message": "前端尚未构建。开发模式请运行 frontend 下的 npm run dev；"
                       "或执行 npm run build 后重启后端。",
            "api": "/docs",
        }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=False)
