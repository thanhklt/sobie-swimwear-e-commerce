"""Cookie, trang được bảo vệ và dependency dùng chung cho router identity."""

import re
from typing import Annotated
from urllib.parse import unquote

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse, Response

from app.security.session import PORTAL_SESSION_COOKIE, STOREFRONT_SESSION_COOKIE
from app.shared.web.rendering import templates

from ..schemas import Role, SessionPortal
from ..service import (
    AccountService,
    AdminAccountService,
    EmailRegistrationService,
    GoogleAuthService,
    SessionService,
)

_BROWSER_COOKIE = "__Host-sobie-registration"
_BROWSER_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
_BROWSER_SECONDS = 3600
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
_ORIGIN_FORM_HEADERS = _NO_STORE | {"Referrer-Policy": "strict-origin"}
_COOKIE_FLAGS = {"httponly": True, "secure": True, "samesite": "lax"}
_SESSION_COOKIES = {
    SessionPortal.STOREFRONT: STOREFRONT_SESSION_COOKIE,
    SessionPortal.PORTAL: PORTAL_SESSION_COOKIE,
}


_ROLE_LABELS = {Role.CUSTOMER: "Khách hàng", Role.EMPLOYEE: "Nhân viên", Role.ADMIN: "Admin"}


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303, headers=_NO_STORE)


def _home(request: Request) -> RedirectResponse:
    return _redirect(request.url_for("root").path)


def _valid_storefront_return_url(request: Request, path: str | None) -> str | None:
    if not path or "#" in path or re.search(r"%(?![0-9A-Fa-f]{2})", path):
        return None
    decoded = path
    while True:
        if "\\" in decoded or any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in decoded):
            return None
        next_value = unquote(decoded)
        if next_value == decoded:
            break
        decoded = next_value

    pathname = path.partition("?")[0]
    allowed = ("root", "storefront_search", "checkout", "customer_wishlist")
    if pathname in (request.url_for(name).path for name in allowed):
        return path
    product_id = pathname.rsplit("/", 1)[-1]
    if re.fullmatch(r"SP-[0-9]{4}", product_id):
        if pathname == request.url_for("storefront_product_detail", product_id=product_id).path:
            return path
    return None


def _requested_return_url(request: Request, paths: list[str]) -> str | None:
    return _valid_storefront_return_url(request, paths[0]) if len(paths) == 1 else None


def _browser_cookie(request: Request) -> str | None:
    value = request.cookies.get(_BROWSER_COOKIE, "")
    return value if _BROWSER_TOKEN.fullmatch(value) else None


def _set_browser_cookie(response: Response, browser: str) -> None:
    response.set_cookie(
        _BROWSER_COOKIE,
        browser,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=_BROWSER_SECONDS,
    )


def _set_session_cookie(response: Response, portal: SessionPortal, token: str) -> None:
    response.set_cookie(_SESSION_COOKIES[portal], token, **_COOKIE_FLAGS)


def _protected_page(request: Request, template: str, context: dict, status: int = 200) -> Response:
    # Trang có biểu mẫu POST phải gửi strict-origin; no-referrer làm trình duyệt gửi Origin: null.
    return templates.TemplateResponse(
        request,
        template,
        context,
        status_code=status,
        headers=_ORIGIN_FORM_HEADERS,
    )


async def _get_sessions_service(request: Request) -> SessionService:
    return request.app.state.identity.sessions


async def _get_registration_service(request: Request) -> EmailRegistrationService:
    return request.app.state.identity.registration


async def _get_google_service(request: Request) -> GoogleAuthService:
    return request.app.state.identity.google


async def _get_account_service(request: Request) -> AccountService:
    return request.app.state.identity.account


async def _get_admin_service(request: Request) -> AdminAccountService:
    return request.app.state.identity.admin


_SessionServiceDep = Annotated[SessionService, Depends(_get_sessions_service)]
_RegistrationServiceDep = Annotated[EmailRegistrationService, Depends(_get_registration_service)]
_GoogleServiceDep = Annotated[GoogleAuthService, Depends(_get_google_service)]
_AccountServiceDep = Annotated[AccountService, Depends(_get_account_service)]
_AdminServiceDep = Annotated[AdminAccountService, Depends(_get_admin_service)]
