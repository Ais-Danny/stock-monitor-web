"""数据服务公共工具。"""

from __future__ import annotations


def to_prefixed(code: str) -> str:
    """确保代码带有 sh/sz/bj 前缀。"""
    code = (code or "").strip()
    if code.startswith(("sh", "sz", "bj")):
        return code
    if code.startswith(("0", "3", "1")):
        return "sz" + code
    if code.startswith(("4", "8", "92")):
        return "bj" + code
    return "sh" + code


def plain_code(code: str) -> str:
    """去掉市场前缀，返回 6 位数字代码。"""
    if code and code[:2] in ("sh", "sz", "bj"):
        return code[2:]
    return code or ""


def market_prefix(m, code: str) -> str:
    """东财市场标记 → 前缀（1=沪，其余=深；北交所按代码段判断）。"""
    code = str(code or "")
    if code[:1] in ("4", "8") or code.startswith("92"):
        return "bj"
    try:
        is_sh = int(m) == 1
    except (TypeError, ValueError):
        is_sh = False
    return "sh" if is_sh else "sz"


def safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int = 0) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

# 顶栏固定展示的四大指数
INDICES = ["sh000001", "sz399001", "sz399006", "sh000688"]
