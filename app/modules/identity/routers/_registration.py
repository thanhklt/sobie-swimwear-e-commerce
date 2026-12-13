import logging
from collections.abc import Awaitable, Callable
from dataclasses import replace
from secrets import token_urlsafe
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response

from app.security.origin import has_allowed_origin, origin_rejected
from app.shared.web.rendering import templates

from .. import schemas
from ..schemas import RegistrationResult, SessionPortal
from ._auth import _login_page
from ._web import (
    _BROWSER_COOKIE,
    _ORIGIN_FORM_HEADERS,
    _home,
    _redirect,
    _requested_return_url,
    _set_browser_cookie,
    _set_session_cookie,
    _valid_storefront_return_url,
)

logger = logging.getLogger(__package__)


def _render_registration(
    request: Request, options: schemas.LoginQuery, browser: str | None, result: RegistrationResult
) -> Response:
    return_url = _valid_storefront_return_url(request, result.return_url) or _requested_return_url(
        request, options.return_url
    )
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
        response = _login_page(request, options, result=replace(result, return_url=return_url))
    else:
        browser = browser or token_urlsafe(32)
        response = templates.TemplateResponse(
            request,
            "identity/storefront/register/register.html",
            {
                "result": result,
                "return_query": return_query,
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
    options: schemas.LoginQuery,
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
        result = RegistrationResult(message="Lượt xác minh đã hết hạn. Vui lòng bắt đầu lại.", status=400)
        return _render_registration(request, options, browser, result)

    try:
        result = await action(browser)
    except Exception as exc:
        logger.warning("Registration request failed (%s)", type(exc).__name__)
        result = RegistrationResult(
            message="Dịch vụ xác minh tạm thời không khả dụng. Vui lòng thử lại.", status=503
        )
    return _render_registration(request, options, browser, replace(result, login=True) if login else result)
