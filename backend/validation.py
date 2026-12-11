"""股票代码校验与归一化（复用原 app.py 的规则）。"""

from __future__ import annotations

import re

from .services.common import to_prefixed

CODE_RE = re.compile(r"^(sh|sz|bj)?\d{6}$")
IMPORT_CODE_RE = re.compile(r"^(?:(sh|sz|bj))?(\d{6})(?:\.(sh|sz|bj|ss))?$", re.I)


def valid_code(raw: str) -> bool:
    return bool(CODE_RE.match((raw or "").strip()))


def normalize_code(raw: str) -> str | None:
    code = (raw or "").strip()
    if not valid_code(code):
        return None
    return to_prefixed(code)


def normalize_import_code(raw: str) -> str | None:
    """解析导入代码：600519 / sh600519 / 600519.SH / 600519.SS。"""
    m = IMPORT_CODE_RE.match(str(raw or "").strip())
    if not m:
        return None
    prefix = (m.group(1) or m.group(3) or "").lower()
    if prefix == "ss":
        prefix = "sh"
    code = m.group(2)
    return f"{prefix}{code}" if prefix else to_prefixed(code)


def normalize_codes(raw: str | list[str] | None, limit: int = 200) -> list[str]:
    """支持逗号分隔字符串或列表，返回去重后的带前缀代码。"""
    if raw is None:
        return []
    parts = raw.split(",") if isinstance(raw, str) else raw
    codes: list[str] = []
    for part in parts:
        code = normalize_code(str(part))
        if code and code not in codes:
            codes.append(code)
        if len(codes) >= limit:
            break
    return codes
