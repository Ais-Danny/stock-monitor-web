"""股票搜索。

⚠ 服务端会按客户端特征分流：同一个 URL、同一个 UA，curl 拿到新版
`QuotationCodeTable` JSON，而 requests 会稳定拿到 2023 年的旧版 JSONP 缓存。
因此主路径刻意使用 subprocess 调 curl；失败时才回退 requests。
"""

from __future__ import annotations

import json
import re
import subprocess
from typing import List
from urllib.parse import quote

import requests

from .common import UA, to_prefixed

_TOKEN = "D43BF722C8E33BDC906FB84D85E326E8"


def _load_payload(text: str):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None


def _fetch_via_curl(url: str) -> str:
    proc = subprocess.run(
        ["curl", "-s", "--max-time", "10", url],
        capture_output=True, timeout=15,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"curl exit {proc.returncode}")
    return proc.stdout.decode("utf-8", errors="replace")


def _fetch_via_requests(url: str) -> str:
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=8)
    return resp.text


def _items_from_payload(data) -> list:
    if not isinstance(data, dict):
        return []
    table = data.get("QuotationCodeTable")
    if isinstance(table, dict):
        items = table.get("Data")
        if isinstance(items, list):
            return items
    # 旧版 schema 兜底（结构不同，通常无 AStock 分类）
    passport = data.get("passportWeb")
    if isinstance(passport, dict):
        items = passport.get("Data") or passport.get("data")
        if isinstance(items, list):
            return items
    return []


def search_stocks(keyword: str, count: int = 20) -> List[dict]:
    keyword = (keyword or "").strip()
    if not keyword:
        return []
    url = (
        "https://searchadapter.eastmoney.com/api/suggest/get"
        f"?input={quote(keyword)}&type=14&token={_TOKEN}&count={int(count)}"
    )
    payload = None
    try:
        payload = _load_payload(_fetch_via_curl(url))
    except Exception as e:  # noqa: BLE001
        print(f"[SearchService] curl 搜索失败，回退 requests: {e}")
    if payload is None:
        try:
            payload = _load_payload(_fetch_via_requests(url))
        except Exception as e:  # noqa: BLE001
            print(f"[SearchService] 搜索失败: {e}")
            return []

    out: List[dict] = []
    for item in _items_from_payload(payload):
        if item.get("Classify") != "AStock":
            continue
        code = str(item.get("Code", "")).strip()
        if not code:
            continue
        jys = str(item.get("JYS", "") or "")
        prefix = {"2": "sh", "6": "sz"}.get(jys, "")
        prefixed = prefix + code if prefix else to_prefixed(code)
        out.append({
            "code": code,
            "name": str(item.get("Name", "")).strip(),
            "jys": jys,
            "prefixed": prefixed,
            "market": "沪市" if prefix == "sh" else ("深市" if prefix == "sz" else ""),
        })
    return out
