"""Endpoint storefront cho đăng ký email và xác thực Google."""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from secrets import token_urlsafe
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, Response

from app.security.origin import has_allowed_origin, origin_rejected
from app.shared.web.rendering import templates

from ..schemas import RegistrationResult, SessionPortal
from ._web import (
    _BROWSER_COOKIE,
    _ORIGIN_FORM_HEADERS,
    _browser_cookie,
    _home,
    _redirect,
    _requested_return_url,
    _set_browser_cookie,
    _set_session_cookie,
    _valid_storefront_return_url,
    GoogleServiceDep,
    RegistrationServiceDep,
)
from .auth import _login_page

router = APIRouter(tags=["identity:registration"])
logger = logging.getLogger(__package__)


def _render_registration(
    request: Request, browser: str | None, result: RegistrationResult
) -> Response:
    return_url = _valid_storefront_return_url(request, result.return_url) or _requested_return_url(request)
    query = {"return_url": return_url} if return_url else {}
    return_query = "?" + urlencode(query) if query else ""
    if result.location:
        response = _redirect(result.location)
    elif result.stage == "registered":
        response = _redirect(request.url_for("storefront_login").path + return_query)
    elif result.stage == "signed_in":
        return_url = _valid_storefront_return_url(request, result.return_url)
        default_route = "checkout" if result.checkout else "root"
        response = _redirect(return_url or request.url_for(default_route).path)
        _set_session_cookie(response, SessionPortal.STOREFRONT, result.session_token)
        response.delete_cookie(_BROWSER_COOKIE, secure=True, httponly=True, samesite="lax")
        return response
    elif result.login:
        response = _login_page(request, result=replace(result, return_url=return_url))
    else:
        browser = browser or token_urlsafe(32)
        response = templates.TemplateResponse(
            request,
            "identity/registration/register.html",
            {
                "result": result, "return_query": return_query,
                "restart_query": "?" + urlencode({"restart": "1", **query}),
            },
            status_code=result.status,
            # A native form POST from a no-referrer page would send Origin: null.
            headers=_ORIGIN_FORM_HEADERS,
        )
    if browser:
        _set_browser_cookie(response, browser)
    return response


async def _run_registration(
    request: Request,
    browser: str | None,
    action: Callable[[str], Awaitable[RegistrationResult]],
    *,
    create_browser: bool = False,
    login: bool = False,
) -> Response:
    if request.method == "POST" and not has_allowed_origin(request):
        return origin_rejected()

    if request.state.auth_session is not None:
        return _home(request)

    if create_browser:
        browser = browser or token_urlsafe(32)
    if browser is None:
        result = RegistrationResult(
            message="Lượt xác minh đã hết hạn. Vui lòng bắt đầu lại.", status=400
        )
        return _render_registration(request, browser, result)

    try:
        result = await action(browser)
    except Exception as exc:
        logger.warning("Registration request failed (%s)", type(exc).__name__)
        result = RegistrationResult(
            message="Dịch vụ xác minh tạm thời không khả dụng. Vui lòng thử lại.", status=503
        )
    return _render_registration(request, browser, replace(result, login=True) if login else result)


@router.get("/register", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 1; 1a (specs/use-cases/identity/UC-01-register-account.md)
async def registration_form(request: Request, registration: RegistrationServiceDep, restart: str = "") -> Response:
    if request.state.auth_session is not None:
        return _home(request)
    browser = _browser_cookie(request)
    if browser and restart != "1":
        return await _run_registration(request, browser, registration.get_registration_stage)
    return _render_registration(request, browser, RegistrationResult())


@router.post("/register/email", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 2–3; E1, E3 (specs/use-cases/identity/UC-01-register-account.md)
async def request_registration_otp(
    request: Request, registration: RegistrationServiceDep, email: Annotated[str, Form()] = ""
) -> Response:
    return await _run_registration(
        request, _browser_cookie(request),
        lambda browser: registration.start_email_registration(browser, email),
    )


@router.post("/register/otp/resend", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — 4a; E5 (specs/use-cases/identity/UC-01-register-account.md)
async def resend_registration_otp(request: Request, registration: RegistrationServiceDep) -> Response:
    return await _run_registration(
        request, _browser_cookie(request), registration.resend_email_challenge
    )


@router.post("/register/otp", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 4–5; E4 (specs/use-cases/identity/UC-01-register-account.md)
async def verify_registration_otp(
    request: Request, registration: RegistrationServiceDep, otp: Annotated[str, Form()] = ""
) -> Response:
    return await _run_registration(
        request, _browser_cookie(request),
        lambda browser: registration.verify_registration_email(browser, otp),
    )


@router.post("/register/password", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 6–8; E6, E7 (specs/use-cases/identity/UC-01-register-account.md)
async def create_registration_password(
    request: Request,
    registration: RegistrationServiceDep,
    password: Annotated[str, Form()] = "",
    password_confirmation: Annotated[str, Form()] = "",
) -> Response:
    return await _run_registration(
        request, _browser_cookie(request),
        lambda browser: registration.complete_email_registration(browser, password, password_confirmation),
    )


@router.get("/register/google", response_class=HTMLResponse)
# UC-01 1b.1; UC-02 1a, 1c, 1e — Khởi tạo luồng Google và giữ đích quay lại hợp lệ.
async def start_google_registration(request: Request, google: GoogleServiceDep, login: str = "") -> Response:
    return_url = _requested_return_url(request)
    if return_url and request.state.auth_session is not None:
        return _redirect(return_url)
    return await _run_registration(
        request, _browser_cookie(request),
        lambda browser: google.begin_google_registration(browser, return_url=return_url, login=login == "1"),
        create_browser=True,
        login=login == "1",
    )


@router.get("/register/google/callback", response_class=HTMLResponse)
# UC-01 1b.2–5, E1, E6, E8; UC-02 1a, 1c, 1d, E6 — Nhận callback và đặt cookie phiên storefront.
async def google_registration_callback(
    request: Request, google: GoogleServiceDep, state: str = "", code: str = "", error: str = ""
) -> Response:
    if any(len(request.query_params.getlist(name)) > 1 for name in ("state", "code", "error")):
        state, code = "", ""
    return await _run_registration(
        request, _browser_cookie(request),
        lambda browser: google.complete_google_registration(
            browser, state=state, code=code, provider_error=error
        ),
    )
