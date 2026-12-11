"""同花顺自选同步（非官方接口）。

登录链路参考 sunnysab/ths-favorite：
1. auth.10jqka.com.cn/verify2 获取 RSA 公钥；
2. 加密账号密码后 unified_login；
3. mainverify 获取 signvalid；
4. upass.10jqka.com.cn/docookie2.php 换取 Cookie；
5. t.10jqka.com.cn/newcircle/group/getSelfStockWithMarket/ 拉取「我的自选」。

该接口非同花顺官方公开接口，可能变更或触发风控；失败时由前端提示改用粘贴导入。
"""

from __future__ import annotations

import base64
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Tuple

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

AUTH_BASE = "https://auth.10jqka.com.cn"
UPASS_BASE = "https://upass.10jqka.com.cn"
VERIFY_PATH = "/verify2"
DOC_COOKIE_PATH = "/docookie2.php"
SELF_STOCK_URL = (
    "https://t.10jqka.com.cn/newcircle/group/getSelfStockWithMarket/"
)

AUTH_UA = "Tonghuashun/7.0.10 CFNetwork/1333.0.4 Darwin/21.5.0"
APP_UA = (
    "Hexin_Gphone/11.28.03 (Royal Flush) hxtheme/0 "
    "innerversion/G037.09.028.1.32 followPhoneSystemTheme/0 "
    "userid/000000000 getHXAPPAccessibilityMode/0 hxNewFont/1 isVip/0 "
    "getHXAPPFontSetting/normal getHXAPPAdaptOldSetting/0 okhttp/3.14.9"
)
IMEI_ENCODED = "ZjI6MDY6NGE6NzI6MjQ6NTA="
QSID = "8003"
PRODUCT = "S01"
SECURITIES = r"%E5%90%8C%E8%8A%B1%E9%A1%BA%E8%BF%9C%E8%88%AA%E7%89%88"
RSA_VERSION_FALLBACK = "default_5"
TA_APP_ID = "2022021114090152"
TIMEOUT = 10.0

# 同花顺 marketid → 市场前缀；未列出的市场（指数/港股/美股/基金等）跳过
MARKET_PREFIX: Dict[str, str] = {
    "17": "sh",
    "18": "sh",
    "20": "sh",
    "22": "sh",
    "33": "sz",
    "36": "sz",
    "38": "sz",
    "71": "bj",
    "151": "bj",
}


class ThsError(Exception):
    """同花顺接口错误，status_code 直接用于 API 响应。"""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ThsAuthError(ThsError):
    def __init__(self, message: str = "同花顺登录已失效，请重新输入账号密码") -> None:
        super().__init__(message, 400)


def _parse_xml(text: str, action: str) -> ET.Element:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ThsError(f"{action}响应解析失败，请稍后重试") from exc
    ret = root.find("ret")
    if ret is None:
        raise ThsError(f"{action}响应格式异常")
    code = ret.attrib.get("code")
    if str(code) != "0":
        msg = ret.attrib.get("msg") or "未知错误"
        raise ThsError(f"{action}失败：{msg}")
    return root


def _rsa_encrypt(public_key_pem: str, value: str) -> str:
    pem = (public_key_pem or "").strip().replace("\\n", "\n")
    if "BEGIN PUBLIC KEY" not in pem:
        pem = f"-----BEGIN PUBLIC KEY-----\n{pem}\n-----END PUBLIC KEY-----"
    try:
        public_key = serialization.load_pem_public_key(pem.encode("ascii"))
        encrypted = public_key.encrypt(value.encode("utf-8"), padding.PKCS1v15())
    except Exception as exc:  # noqa: BLE001
        raise ThsError("同花顺加密公钥解析失败，请稍后重试") from exc
    return base64.b64encode(encrypted).decode("ascii")


def _parse_passport(passport: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for chunk in (passport or "").split("|"):
        if not chunk or "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def _cookies_from_header(header: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for segment in (header or "").split(","):
        pair = segment.split(";", 1)[0]
        if "=" not in pair:
            continue
        name, value = pair.split("=", 1)
        out[name.strip()] = value.strip()
    return out


def login(username: str, password: str) -> Dict[str, str]:
    """同花顺账号密码登录，返回 Cookie；不保存账号密码。"""
    username = (username or "").strip()
    if not username or not password:
        raise ThsError("请输入同花顺账号和密码", 400)

    session = requests.Session()
    session.headers.update({"User-Agent": AUTH_UA})

    def get_xml(params: dict, action: str) -> ET.Element:
        try:
            resp = session.get(
                f"{AUTH_BASE}{VERIFY_PATH}",
                params=params,
                timeout=TIMEOUT,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise ThsError(f"同花顺{action}请求失败，请检查服务器网络") from exc
        return _parse_xml(resp.text, action)

    rsa_root = get_xml(
        {"reqtype": "do_rsa", "type": "get_pubkey"}, "获取登录公钥"
    )
    item = rsa_root.find("item")
    if item is None:
        raise ThsError("同花顺登录公钥缺失")
    pubkey = item.attrib.get("pubkey")
    if not pubkey:
        raise ThsError("同花顺登录公钥缺失")
    rsa_version = item.attrib.get("rsa_version") or RSA_VERSION_FALLBACK

    login_root = get_xml(
        {
            "account": _rsa_encrypt(pubkey, username),
            "msg": "1",
            "passwd": _rsa_encrypt(pubkey, password),
            "reqtype": "unified_login",
            "rsa_version": rsa_version,
            "ta_appid": TA_APP_ID,
        },
        "登录",
    )
    item = login_root.find("item")
    if item is None:
        raise ThsError("同花顺登录响应异常")
    userid = item.attrib.get("userid")
    sessionid = item.attrib.get("sessionid")
    account = item.attrib.get("account")
    if not all([userid, sessionid, account]):
        raise ThsError("同花顺登录失败，请检查账号密码")
    rsa_version = item.attrib.get("rsa_version") or rsa_version

    verify_root = get_xml(
        {
            "reqtype": "mainverify",
            "userid": userid,
            "sessionid": sessionid,
            "qsid": QSID,
            "product": PRODUCT,
            "version": "11.4.1.3",
            "imei": IMEI_ENCODED,
            "sdsn": "",
            "rsa_version": rsa_version,
            "nohqlist": "0",
            "securities": SECURITIES,
        },
        "登录校验",
    )
    item = verify_root.find("item")
    if item is None:
        raise ThsError("同花顺登录校验响应异常")
    passport = _parse_passport(item.attrib.get("passport", ""))
    signvalid = passport.get("signvalid")
    if not signvalid:
        raise ThsError("同花顺登录校验失败，可能需要短信或验证码验证")

    try:
        resp = session.get(
            f"{UPASS_BASE}{DOC_COOKIE_PATH}",
            params={
                "userid": userid,
                "sessionid": sessionid,
                "signvalid": signvalid,
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ThsError("同花顺 Cookie 获取失败，请检查服务器网络") from exc

    cookies = dict(session.cookies.get_dict())
    cookies.update(resp.cookies.get_dict())
    if not cookies:
        cookies = _cookies_from_header(resp.headers.get("Set-Cookie", ""))
    if not cookies:
        raise ThsError("同花顺登录未返回有效 Cookie")
    return cookies


def fetch_self_stocks(cookies: Dict[str, str]) -> Tuple[List[str], int]:
    """返回 (带市场前缀的去重代码列表, 跳过的非 A 股数量)。"""
    if not cookies:
        raise ThsAuthError()
    try:
        resp = requests.get(
            SELF_STOCK_URL,
            headers={"User-Agent": APP_UA},
            cookies=cookies,
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise ThsError("同花顺自选请求失败，请检查服务器网络") from exc
    if resp.status_code in (401, 403):
        raise ThsAuthError()
    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        raise ThsError("同花顺自选接口返回异常") from exc
    try:
        payload = resp.json()
    except ValueError as exc:
        raise ThsError("同花顺自选接口返回格式异常") from exc
    if not isinstance(payload, dict):
        raise ThsError("同花顺自选接口返回格式异常")
    error_code = payload.get("errorCode")
    if error_code != 0:
        message = payload.get("errorMsg") or "同花顺自选接口返回错误"
        if str(error_code) in ("401", "403", "1001"):
            raise ThsAuthError()
        raise ThsError(str(message))
    result = payload.get("result")
    if not isinstance(result, list):
        raise ThsError("同花顺自选接口缺少 result 列表")

    codes: List[str] = []
    skipped = 0
    for entry in result:
        if not isinstance(entry, dict):
            skipped += 1
            continue
        code = str(entry.get("code") or "").strip()
        marketid = str(entry.get("marketid") or "").strip()
        prefix = MARKET_PREFIX.get(marketid)
        if prefix is None or len(code) != 6 or not code.isdigit():
            skipped += 1
            continue
        prefixed = f"{prefix}{code}"
        if prefixed not in codes:
            codes.append(prefixed)
    return codes, skipped


@dataclass
class _CachedCookies:
    cookies: Dict[str, str]
    expires_at: float


class ThsSessionStore:
    """按应用用户缓存同花顺 Cookie，仅存内存。"""

    def __init__(self, ttl_seconds: int = 24 * 3600) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._data: Dict[int, _CachedCookies] = {}

    def get(self, user_id: int) -> Dict[str, str] | None:
        now = time.time()
        with self._lock:
            entry = self._data.get(user_id)
            if entry is None:
                return None
            if entry.expires_at <= now:
                self._data.pop(user_id, None)
                return None
            return dict(entry.cookies)

    def set(self, user_id: int, cookies: Dict[str, str]) -> None:
        with self._lock:
            self._data[user_id] = _CachedCookies(
                cookies=dict(cookies),
                expires_at=time.time() + self._ttl,
            )

    def clear(self, user_id: int) -> None:
        with self._lock:
            self._data.pop(user_id, None)


class ThsRateLimiter:
    """简单频率限制：同步间隔 + 登录失败次数。"""

    def __init__(self, min_interval: float = 5.0, max_failures: int = 5,
                 window: float = 300.0) -> None:
        self._min_interval = min_interval
        self._max_failures = max_failures
        self._window = window
        self._lock = threading.Lock()
        self._last: Dict[int, float] = {}
        self._failures: Dict[int, List[float]] = {}

    def check_sync(self, user_id: int) -> None:
        now = time.time()
        with self._lock:
            last = self._last.get(user_id, 0.0)
            if now - last < self._min_interval:
                raise ThsError("操作过于频繁，请稍后再试", 429)
            self._last[user_id] = now

    def check_login(self, user_id: int) -> None:
        now = time.time()
        with self._lock:
            items = [
                ts for ts in self._failures.get(user_id, []) if now - ts < self._window
            ]
            self._failures[user_id] = items
            if len(items) >= self._max_failures:
                raise ThsError("同花顺登录尝试次数过多，请 5 分钟后再试", 429)

    def record_failure(self, user_id: int) -> None:
        with self._lock:
            self._failures.setdefault(user_id, []).append(time.time())

    def reset_failures(self, user_id: int) -> None:
        with self._lock:
            self._failures.pop(user_id, None)
