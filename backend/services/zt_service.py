"""东方财富涨停池 / 炸板池 —— 连板梯队数据服务。

数据来源（均已实测）：
  涨停池 https://push2ex.eastmoney.com/getTopicZTPool
  炸板池 https://push2ex.eastmoney.com/getTopicZBPool

⚠ 实测出来的坑（改本文件前必读）：
 1. 非交易日不会返回 data:null，而是 data={"tc":0,...,"pool":[]}。
    判断某日有数据只能看 tc > 0 或 pool 非空。
 2. data.qdate 恒等于服务端最新交易日，不随 date 参数变化；
    数据归属日只能取我们自己请求的 date。
 3. 越界 date（如 99999999）会静默返回最新交易日数据而不报错。
 4. 必须带 Referer，否则被拒；p/ztp 单位是千分之一元；fbt/lbt 是 int。
 5. 炸板池没有 lbc，只能回退 zttj{days,ct}；lbc=1 的首板若 zttj.ct>1，
    必须显示「N天M板」而不是「N天1板」。
"""

from __future__ import annotations

import datetime
import json
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple


from ..paths import CACHE_DIR
from .common import UA, get_with_retry, market_prefix, safe_float, safe_int

try:
    from zoneinfo import ZoneInfo

    _CN_TZ = ZoneInfo("Asia/Shanghai")
except Exception:  # noqa: BLE001
    # 中国无夏令时，固定 UTC+8，避免 Windows 缺少 IANA tzdata 时出错
    _CN_TZ = datetime.timezone(datetime.timedelta(hours=8))


def _now_cn() -> datetime.datetime:
    """统一使用北京时间，避免 Linux 服务器时区不同导致缓存日期/终结判断错位。"""
    return datetime.datetime.now(_CN_TZ)


_ZT_URL = "https://push2ex.eastmoney.com/getTopicZTPool"
_ZB_URL = "https://push2ex.eastmoney.com/getTopicZBPool"
_UT = "7eea3edcaed734bea9cbfc24409ed989"

_PAGE_SIZE = 1000
_MAX_PAGES = 6
_MAX_BACKFILL_DAYS = 10
_FINAL_AFTER = "15:05:00"

_HEADERS = {
    "Referer": "https://quote.eastmoney.com/",
    "User-Agent": UA,
}
_INDEX_URL = "http://qt.gtimg.cn/q=sh000001"

_FETCH_LOCK = threading.RLock()
_PREV_LOCK = threading.RLock()
_MEMO: Optional["ZtSnapshot"] = None
_MEMO_TS = 0.0
_PREV_MEMO: Dict[str, Optional["ZtSnapshot"]] = {}


def _fmt_seal_time(t) -> str:
    i = safe_int(t)
    if i <= 0:
        return "--:--"
    s = f"{i:06d}"
    return f"{s[:2]}:{s[2:4]}"


@dataclass
class LimitUpStock:
    code: str
    name: str
    price: float
    change_pct: float
    boards: int
    stat_days: int
    stat_ct: int
    first_seal: str
    last_seal: str
    break_times: int
    seal_fund: float
    amount: float
    turnover: float
    float_mv: float
    amplitude: float
    industry: str
    is_broken: bool

    @property
    def plain_code(self) -> str:
        return self.code[2:] if self.code[:2] in ("sh", "sz", "bj") else self.code

    @property
    def board_label(self) -> str:
        if self.is_broken:
            if self.stat_days or self.stat_ct:
                return f"{self.stat_days}天{self.stat_ct}板"
            return "--"
        if self.boards == 1:
            if self.stat_ct > 1 and self.stat_days > 1:
                return f"{self.stat_days}天{self.stat_ct}板"
            return f"{self.stat_days}天1板" if self.stat_days > 1 else "首板"
        return f"{self.boards}板"


@dataclass
class ZtSnapshot:
    qdate: str
    fetched_for: str
    fetched_at: str
    limit_up: List[LimitUpStock] = field(default_factory=list)
    broken: List[LimitUpStock] = field(default_factory=list)

    @property
    def qdate_display(self) -> str:
        q = self.qdate
        if len(q) == 8:
            return f"{q[:4]}-{q[4:6]}-{q[6:]}"
        return q

    @property
    def consecutive(self) -> List[LimitUpStock]:
        return sorted(
            (s for s in self.limit_up if s.boards >= 2),
            key=lambda s: (-s.boards, s.first_seal),
        )

    @property
    def first_board(self) -> List[LimitUpStock]:
        return sorted(
            (s for s in self.limit_up if s.boards == 1),
            key=lambda s: s.first_seal,
        )

    def industry_stats(self) -> List[Tuple[str, int, int, float]]:
        stats: Dict[str, List[float]] = {}
        for s in self.limit_up:
            ind = (s.industry or "其他").strip() or "其他"
            d = stats.setdefault(ind, [0, 0, 0.0])
            d[0] += 1
            if s.boards >= 2:
                d[1] += 1
            d[2] += s.seal_fund
        return sorted(
            ((k, int(v[0]), int(v[1]), v[2]) for k, v in stats.items()),
            key=lambda x: (-x[1], -x[3]),
        )


# ── 网络 ──

def _fetch_page(url: str, date_str: str, page_index: int) -> Optional[dict]:
    params = {
        "ut": _UT,
        "dpt": "wz.ztzt",
        "Pageindex": page_index,
        "pagesize": _PAGE_SIZE,
        "sort": "fbt:asc",
        "date": date_str,
        "_": str(int(_now_cn().timestamp() * 1000)),
    }
    try:
        resp = get_with_retry(url, params=params, headers=_HEADERS)
        data = (resp.json() or {}).get("data")
        return data if isinstance(data, dict) else None
    except Exception as e:  # noqa: BLE001
        print(f"[ZtService] 拉取失败 {url} date={date_str}: {e}")
        return None


def _fetch_pool(url: str, date_str: str) -> Optional[dict]:
    first = _fetch_page(url, date_str, 0)
    if first is None:
        return None
    pool = list(first.get("pool") or [])
    total = safe_int(first.get("tc"))
    page = 1
    while len(pool) < total and page < _MAX_PAGES:
        nxt = _fetch_page(url, date_str, page)
        if not nxt:
            break
        rows = nxt.get("pool") or []
        if not rows:
            break
        pool.extend(rows)
        page += 1
    first["pool"] = pool
    return first


def _has_data(data: Optional[dict]) -> bool:
    return bool(data) and (safe_int(data.get("tc")) > 0 or bool(data.get("pool")))


def _latest_trade_date_hint() -> Optional[str]:
    try:
        resp = get_with_retry(_INDEX_URL, headers=_HEADERS)
        text = resp.content.decode("gbk", errors="replace")
        import re
        m = re.search(r'"(.*)"', text)
        if not m:
            return None
        fields = m.group(1).split("~")
        if len(fields) <= 30:
            return None
        ts = fields[30].strip()
        if len(ts) >= 8 and ts[:8].isdigit():
            return ts[:8]
    except Exception as e:  # noqa: BLE001
        print(f"[ZtService] 交易日校准失败: {e}")
    return None


def _parse_row(raw: dict, is_broken: bool) -> Optional[LimitUpStock]:
    try:
        code = str(raw.get("c", "")).strip()
        if not code:
            return None
        zttj = raw.get("zttj") if isinstance(raw.get("zttj"), dict) else {}
        stat_days = safe_int(zttj.get("days"))
        stat_ct = safe_int(zttj.get("ct"))
        boards = safe_int(raw.get("lbc")) or stat_ct
        return LimitUpStock(
            code=market_prefix(raw.get("m"), code) + code,
            name=str(raw.get("n", "")).strip() or code,
            price=safe_float(raw.get("p")) / 1000.0,
            change_pct=safe_float(raw.get("zdp")),
            boards=boards,
            stat_days=stat_days,
            stat_ct=stat_ct,
            first_seal=_fmt_seal_time(raw.get("fbt")),
            last_seal=_fmt_seal_time(raw.get("lbt")),
            break_times=safe_int(raw.get("zbc")),
            seal_fund=safe_float(raw.get("fund")),
            amount=safe_float(raw.get("amount")),
            turnover=safe_float(raw.get("hs")),
            float_mv=safe_float(raw.get("ltsz")),
            amplitude=safe_float(raw.get("zf")),
            industry=str(raw.get("hybk", "")),
            is_broken=is_broken,
        )
    except Exception as e:  # noqa: BLE001
        print(f"[ZtService] 解析个股失败 c={raw.get('c')}: {e}")
        return None


def _resolve_trading_day() -> Optional[Tuple[str, dict, dict]]:
    hint = _latest_trade_date_hint()
    today_str = _now_cn().strftime("%Y%m%d")
    if not hint or hint > today_str:
        hint = today_str
    try:
        start = datetime.datetime.strptime(hint, "%Y%m%d").date()
    except ValueError:
        start = _now_cn().date()

    for back in range(_MAX_BACKFILL_DAYS):
        date_str = (start - datetime.timedelta(days=back)).strftime("%Y%m%d")
        zt = _fetch_pool(_ZT_URL, date_str)
        if not _has_data(zt):
            continue
        zb = _fetch_pool(_ZB_URL, date_str) or {}
        return date_str, zt, zb
    return None


def _snapshot_from_pools(qdate: str, fetched_for: str, zt: dict, zb: dict) -> ZtSnapshot:
    return ZtSnapshot(
        qdate=qdate,
        fetched_for=fetched_for,
        fetched_at=_now_cn().strftime("%H:%M:%S"),
        limit_up=[s for s in (_parse_row(r, False) for r in (zt.get("pool") or [])) if s],
        broken=[s for s in (_parse_row(r, True) for r in (zb.get("pool") or [])) if s],
    )


# ── 缓存 ──

def _cache_path(fetched_for: str):
    return CACHE_DIR / f"zt_{fetched_for}.json"


def _snapshot_from_raw(raw: dict) -> ZtSnapshot:
    return ZtSnapshot(
        qdate=raw["qdate"],
        fetched_for=raw["fetched_for"],
        fetched_at=raw.get("fetched_at", ""),
        limit_up=[LimitUpStock(**d) for d in raw.get("limit_up", [])],
        broken=[LimitUpStock(**d) for d in raw.get("broken", [])],
    )


def _load_cache(fetched_for: str) -> Optional[ZtSnapshot]:
    path = _cache_path(fetched_for)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return _snapshot_from_raw(raw)
    except Exception as e:  # noqa: BLE001
        print(f"[ZtService] 读取缓存失败: {e}")
        return None


def _save_cache(snap: ZtSnapshot) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path = _cache_path(snap.fetched_for)
        # 原子写：先写临时文件再 replace，避免并发读到写一半的 JSON
        # （历史/趋势接口会遍历全部缓存文件，半截文件会被当坏缓存跳过）。
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(asdict(snap), ensure_ascii=False), encoding="utf-8"
        )
        tmp.replace(path)
    except Exception as e:  # noqa: BLE001
        print(f"[ZtService] 写缓存失败: {e}")


# qdate 不是今天的缓存（开盘前/竞价时今日涨停池尚无数据，或非交易日）：
# 不能当作最终版全天返回，否则交易日盘中梯队永远停在上一交易日，
# 只有 force 能绕过（2026-12-14 实测）。改为节流复查：缓存抓取后
# _PREV_DAY_RECHECK_SECONDS 内直接返回，超过则重新解析交易日；
# 若仍是上一交易日，新快照的 fetched_at 会刷新，复查间隔随之重置。
_PREV_DAY_RECHECK_SECONDS = 300


def _cache_is_final(snap: ZtSnapshot, today: str) -> bool:
    if snap.qdate != today:
        return False
    return bool(snap.fetched_at) and snap.fetched_at >= _FINAL_AFTER


def _prev_day_cache_fresh(snap: ZtSnapshot, now_cn: datetime.datetime) -> bool:
    """上一交易日缓存是否还在复查间隔内（fetched_at 为当日 HH:MM:SS）。"""
    try:
        fetched = datetime.datetime.strptime(snap.fetched_at, "%H:%M:%S").time()
    except (TypeError, ValueError):
        return False
    age = (
        now_cn.hour * 3600 + now_cn.minute * 60 + now_cn.second
        - (fetched.hour * 3600 + fetched.minute * 60 + fetched.second)
    )
    return 0 <= age < _PREV_DAY_RECHECK_SECONDS


# ── 对外服务 ──

class ZtService:
    @staticmethod
    def fetch_snapshot(force: bool = False) -> Optional[ZtSnapshot]:
        global _MEMO, _MEMO_TS
        with _FETCH_LOCK:
            now = time.time()
            if not force and _MEMO is not None and now - _MEMO_TS < 15:
                return _MEMO
            now_cn = _now_cn()
            today = now_cn.strftime("%Y%m%d")
            if not force:
                cached = _load_cache(today)
                if cached is not None and (
                    _cache_is_final(cached, today)
                    or (
                        cached.qdate != today
                        and _prev_day_cache_fresh(cached, now_cn)
                    )
                ):
                    _MEMO, _MEMO_TS = cached, now
                    return cached
            resolved = _resolve_trading_day()
            if resolved is None:
                print("[ZtService] 未找到可用交易日数据")
                cached = _load_cache(today)
                if cached is not None:
                    _MEMO, _MEMO_TS = cached, now
                return cached
            qdate, zt, zb = resolved
            snap = _snapshot_from_pools(qdate, today, zt, zb)
            _save_cache(snap)
            _MEMO, _MEMO_TS = snap, now
            return snap

    @staticmethod
    def fetch_previous_snapshot(qdate: str) -> Optional[ZtSnapshot]:
        with _PREV_LOCK:
            if qdate in _PREV_MEMO:
                return _PREV_MEMO[qdate]

            best_q = ""
            best: Optional[ZtSnapshot] = None
            if CACHE_DIR.exists():
                for p in CACHE_DIR.glob("zt_*.json"):
                    try:
                        raw = json.loads(p.read_text(encoding="utf-8"))
                        q = str(raw.get("qdate", ""))
                        if not q or q >= qdate or q <= best_q:
                            continue
                        snap = _snapshot_from_raw(raw)
                        best_q, best = q, snap
                    except Exception:  # noqa: BLE001
                        continue
            if best is not None:
                _PREV_MEMO[qdate] = best
                return best

            try:
                start = datetime.datetime.strptime(qdate, "%Y%m%d").date()
            except ValueError:
                return None
            for back in range(1, _MAX_BACKFILL_DAYS + 1):
                date_str = (start - datetime.timedelta(days=back)).strftime("%Y%m%d")
                zt = _fetch_pool(_ZT_URL, date_str)
                if not _has_data(zt):
                    continue
                zb = _fetch_pool(_ZB_URL, date_str) or {}
                snap = _snapshot_from_pools(date_str, date_str, zt, zb)
                _PREV_MEMO[qdate] = snap
                return snap
            # 失败结果不进 memo：旧逻辑把 None 永久缓存，上游一次瞬时失败
            # 就让该日晋级率/昨日竞价直到进程重启都为空。
            return None

    @staticmethod
    def list_cached_dates() -> List[str]:
        dates = set()
        if CACHE_DIR.exists():
            for p in CACHE_DIR.glob("zt_*.json"):
                try:
                    q = str(json.loads(p.read_text(encoding="utf-8")).get("qdate", ""))
                    if q:
                        dates.add(q)
                except Exception:  # noqa: BLE001
                    continue
        return sorted(dates, reverse=True)

    @staticmethod
    def load_snapshot_for(qdate: str) -> Optional[ZtSnapshot]:
        if CACHE_DIR.exists():
            for p in CACHE_DIR.glob("zt_*.json"):
                try:
                    raw = json.loads(p.read_text(encoding="utf-8"))
                    if str(raw.get("qdate", "")) == qdate:
                        return _snapshot_from_raw(raw)
                except Exception:  # noqa: BLE001
                    continue
        zt = _fetch_pool(_ZT_URL, qdate)
        if not _has_data(zt):
            return None
        zb = _fetch_pool(_ZB_URL, qdate) or {}
        return _snapshot_from_pools(qdate, qdate, zt, zb)


# ── 序列化与统计（供 Web 前端） ──

def _stock_dict(s: LimitUpStock) -> dict:
    d = asdict(s)
    d["plain_code"] = s.plain_code
    d["board_label"] = s.board_label
    return d


def _seal_buckets(snap: ZtSnapshot) -> List[dict]:
    counts = [0, 0, 0, 0]
    for s in snap.limit_up:
        t = s.first_seal
        if t == "--:--":
            continue
        if t <= "09:25":
            counts[0] += 1
        elif t <= "10:00":
            counts[1] += 1
        elif t <= "11:30":
            counts[2] += 1
        else:
            counts[3] += 1
    return [
        {"label": "09:25", "count": counts[0]},
        {"label": "≤10:00", "count": counts[1]},
        {"label": "≤11:30", "count": counts[2]},
        {"label": "午后", "count": counts[3]},
    ]


def snapshot_stats(snap: ZtSnapshot) -> dict:
    up = len(snap.limit_up)
    broken = len(snap.broken)
    total = up + broken
    highest = max((s.boards for s in snap.limit_up), default=0)
    seal_total = sum(s.seal_fund for s in snap.limit_up)
    return {
        "up": up,
        "broken": broken,
        "total": total,
        "consecutive": len(snap.consecutive),
        "first_board": len(snap.first_board),
        "highest": highest,
        "broken_rate": round(broken / total * 100, 2) if total else 0.0,
        "seal_total": seal_total,
        "seal_buckets": _seal_buckets(snap),
    }


def snapshot_to_dict(snap: ZtSnapshot) -> dict:
    return {
        "qdate": snap.qdate,
        "qdate_display": snap.qdate_display,
        "fetched_for": snap.fetched_for,
        "fetched_at": snap.fetched_at,
        "limit_up": [_stock_dict(s) for s in snap.limit_up],
        "broken": [_stock_dict(s) for s in snap.broken],
        "stats": snapshot_stats(snap),
        "industries": [
            {"industry": name, "up": up, "consecutive": lian, "seal_fund": fund}
            for name, up, lian, fund in snap.industry_stats()
        ],
    }


def compute_emotion(qdate: str) -> dict:
    """晋级率：昨日涨停股今日仍涨停的比例。"""
    snap = ZtService.load_snapshot_for(qdate)
    if snap is None:
        return {
            "qdate": qdate, "prev_qdate": "", "prev_total": 0,
            "hit": 0, "promo_rate": None,
        }
    prev = ZtService.fetch_previous_snapshot(qdate)
    if prev is None or not prev.limit_up:
        return {
            "qdate": qdate, "prev_qdate": prev.qdate if prev else "",
            "prev_total": 0, "hit": 0, "promo_rate": None,
        }
    prev_codes = {s.plain_code for s in prev.limit_up}
    today_codes = {s.plain_code for s in snap.limit_up}
    hit = len(prev_codes & today_codes)
    return {
        "qdate": qdate,
        "prev_qdate": prev.qdate,
        "prev_qdate_display": prev.qdate_display,
        "prev_total": len(prev_codes),
        "hit": hit,
        "promo_rate": round(hit / len(prev_codes) * 100, 2),
    }


_TREND_MEMO: dict = {"key": None, "rows": []}


def _cache_fingerprint() -> tuple:
    if not CACHE_DIR.exists():
        return ()
    items = []
    for p in sorted(CACHE_DIR.glob("zt_*.json")):
        try:
            st = p.stat()
            items.append((p.name, st.st_mtime_ns, st.st_size))
        except OSError:
            continue
    return tuple(items)


def build_trend() -> List[dict]:
    """把 cache 中每个交易日的快照串成情绪周期序列。

    结果按缓存文件指纹 memo：旧实现每次调用都遍历并解析全部缓存文件
    （load_snapshot_for 还是逐日全表扫描，O(n²) 读文件），情绪页与
    历史页每次打开都重复这笔开销；缓存文件不变时直接返回上次结果。
    """
    fingerprint = _cache_fingerprint()
    if fingerprint and _TREND_MEMO["key"] == fingerprint:
        return list(_TREND_MEMO["rows"])
    dates = sorted(ZtService.list_cached_dates())
    snaps: List[ZtSnapshot] = []
    for q in dates:
        snap = ZtService.load_snapshot_for(q)
        if snap is not None:
            snaps.append(snap)

    rows: List[dict] = []
    for i, snap in enumerate(snaps):
        stats = snapshot_stats(snap)
        promo: Optional[float] = None
        promo_hit = 0
        promo_total = 0
        if i > 0:
            try:
                d1 = datetime.datetime.strptime(snaps[i - 1].qdate, "%Y%m%d")
                d2 = datetime.datetime.strptime(snap.qdate, "%Y%m%d")
                gap = (d2 - d1).days
            except ValueError:
                gap = 99
            if gap <= 4 and snaps[i - 1].limit_up:
                prev_codes = {s.plain_code for s in snaps[i - 1].limit_up}
                today_codes = {s.plain_code for s in snap.limit_up}
                promo_total = len(prev_codes)
                promo_hit = len(prev_codes & today_codes)
                promo = round(promo_hit / promo_total * 100, 2) if promo_total else None
        rows.append({
            "qdate": snap.qdate,
            "qdate_display": snap.qdate_display,
            "up": stats["up"],
            "broken": stats["broken"],
            "rate": stats["broken_rate"],
            "highest": stats["highest"],
            "promo": promo,
            "promo_hit": promo_hit,
            "promo_total": promo_total,
        })
    if fingerprint:
        _TREND_MEMO["key"] = fingerprint
        _TREND_MEMO["rows"] = list(rows)
    return rows


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    snap = ZtService.fetch_snapshot(force="--force" in sys.argv)
    if snap is None:
        print("未取到数据")
        raise SystemExit(1)

    print(
        f"探测日 {snap.fetched_for} → 交易日 {snap.qdate_display}   "
        f"抓取于 {snap.fetched_at}"
    )
    print(f"涨停 {len(snap.limit_up)} 只   炸板 {len(snap.broken)} 只")
    print("连板分布：")
    buckets: Dict[int, int] = {}
    for s in snap.consecutive:
        buckets[s.boards] = buckets.get(s.boards, 0) + 1
    for boards in sorted(buckets, reverse=True):
        print(f"  {boards}板: {buckets[boards]} 只")
    print(f"  首板: {len(snap.first_board)} 只")
    print("\n连板明细：")
    for s in snap.consecutive:
        print(
            f"  {s.plain_code} {s.name:<6} {s.price:>7.2f} "
            f"{s.change_pct:>+7.2f}% {s.board_label:>6} {s.first_seal} "
            f"{s.seal_fund / 1e8:>6.2f}亿 {s.industry}"
        )

