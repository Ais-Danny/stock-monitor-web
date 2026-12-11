"""连板梯队接口（认证 + 强制刷新冷却）。"""

from __future__ import annotations

import re
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Request

from ..auth.dependencies import get_ready_user
from ..db.models import User
from ..services.zt_service import (
    ZtService,
    build_trend,
    compute_emotion,
    snapshot_to_dict,
)

router = APIRouter(prefix="/api/zt", tags=["zt"])

_force_lock = threading.Lock()
_force_at: dict[int, float] = {}


def _force_allowed(request: Request, user: User) -> bool:
    cooldown = request.app.state.settings.force_zt_cooldown_seconds
    now = time.monotonic()
    with _force_lock:
        last = _force_at.get(user.id, 0.0)
        if now - last < cooldown:
            return False
        _force_at[user.id] = now
        return True


@router.get("/snapshot")
def zt_snapshot(
    request: Request,
    force: bool = False,
    user: User = Depends(get_ready_user),
):
    ignored = False
    effective_force = force
    if force and not _force_allowed(request, user):
        ignored = True
        effective_force = False
    snap = ZtService.fetch_snapshot(force=effective_force)
    if snap is None:
        return {"snapshot": None, "error": "未获取到涨停数据"}
    payload = {"snapshot": snapshot_to_dict(snap)}
    if ignored:
        payload["forced_ignored"] = True
    return payload


@router.get("/emotion")
def zt_emotion(
    date: str = "",
    user: User = Depends(get_ready_user),
):
    if not date:
        snap = ZtService.fetch_snapshot()
        if snap is None:
            return {"emotion": None}
        date = snap.qdate
    return {"emotion": compute_emotion(date)}


@router.get("/previous")
def zt_previous(
    date: str,
    user: User = Depends(get_ready_user),
):
    if not re.match(r"^\d{8}$", date):
        raise HTTPException(status_code=400, detail="date 需为 YYYYMMDD")
    snap = ZtService.fetch_previous_snapshot(date)
    if snap is None:
        return {"snapshot": None}
    return {"snapshot": snapshot_to_dict(snap)}


@router.get("/history/dates")
def zt_history_dates(user: User = Depends(get_ready_user)):
    return {"dates": ZtService.list_cached_dates()}


@router.get("/history/{qdate}")
def zt_history(
    qdate: str,
    user: User = Depends(get_ready_user),
):
    if not re.match(r"^\d{8}$", qdate):
        raise HTTPException(status_code=400, detail="日期格式 YYYYMMDD")
    snap = ZtService.load_snapshot_for(qdate)
    if snap is None:
        raise HTTPException(status_code=404, detail="该交易日无缓存或超出历史范围")
    return {"snapshot": snapshot_to_dict(snap)}


@router.get("/trend")
def zt_trend(user: User = Depends(get_ready_user)):
    return {"trend": build_trend()}
