"""Phần dùng chung của các router portal trong promotion (trang quản lý và API kiểm tra form)."""

from urllib.parse import parse_qs, quote, urlencode, urlsplit

from fastapi import Request

from app.modules.identity.facade import Role
from app.security.origin import has_allowed_origin
from app.security.session import require_roles

_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_employee_only = require_roles(Role.EMPLOYEE, login_route="portal_login")


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)


_LIST_PATH = "/portal/promotion/promotions"
_ALLOWED_FILTER_KEYS = ("campaign", "kind", "q", "status", "home", "sort", "date_from", "date_to")


def _append_query_param(url: str, key: str, value: str) -> str:
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}{key}={quote(value, safe='')}"


def _safe_return_url(raw: str | None) -> str:
    """Chỉ giữ đường dẫn nội bộ /portal/promotion/promotions và các tham số lọc sạch (bỏ error/field cũ)."""
    target = (raw or "").strip()
    if not target or any(ch in target for ch in ("\r", "\n", "\x00")):
        return _LIST_PATH
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or parsed.path != _LIST_PATH:
        return _LIST_PATH
    query_items = parse_qs(parsed.query, keep_blank_values=False)
    clean_params = {
        key: query_items[key][0].strip()
        for key in _ALLOWED_FILTER_KEYS
        if key in query_items and query_items[key][0].strip()
    }
    return f"{_LIST_PATH}?{urlencode(clean_params)}" if clean_params else _LIST_PATH
