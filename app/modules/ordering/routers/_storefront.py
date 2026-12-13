"""Phần dùng chung của các router storefront trong ordering (checkout, đơn của khách, API)."""

from urllib.parse import urlencode

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse

from app.error.exceptions import SessionAccessError
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade

_NO_STORE = {"Cache-Control": "no-store"}
# Trang storefront đầy đủ cần số trên header (giỏ, yêu thích) và tóm tắt tài khoản.
_PAGE_DEPENDENCIES = [Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)]


def _require_customer(request: Request):
    actor = request.state.auth_session
    if actor is None:
        return None
    if actor.role != identity_facade.Role.CUSTOMER:
        raise SessionAccessError(status_code=403)
    return actor


def _login_redirect(request: Request, return_path: str) -> RedirectResponse:
    login = request.url_for("storefront_login").path
    query = urlencode({"return_url": return_path})
    return RedirectResponse(f"{login}?{query}", status_code=303, headers=_NO_STORE)
