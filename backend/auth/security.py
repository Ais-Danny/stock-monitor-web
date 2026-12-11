"""密码哈希与会话 token 工具。"""

from __future__ import annotations

import hashlib
import secrets

from pwdlib import PasswordHash

_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bool(_password_hash.verify(password, password_hash))
    except Exception:  # noqa: BLE001
        return False


def new_session_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_new_password(password: str) -> str | None:
    """返回错误文案；合法返回 None。"""
    if len(password) < 8:
        return "新密码至少需要 8 位"
    if len(password) > 128:
        return "新密码过长"
    if password == "admin":
        return "不能继续使用 admin 作为密码"
    return None
