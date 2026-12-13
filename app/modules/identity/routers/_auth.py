from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response
from redis.exceptions import RedisError

from app.database.dependencies import SessionFactoryDep
from app.shared.web.rendering import templates

from ..services import sessions
from .. import schemas
from ..schemas import RegistrationResult, SessionPortal
from ._web import (
    _COOKIE_FLAGS,
    _ORIGIN_FORM_HEADERS,
    _SESSION_COOKIES,
    _home,
    _redirect,
    _requested_return_url,
    _set_session_cookie,
    _valid_storefront_return_url,
)


def _login_page(
    request: Request,
    options: schemas.LoginQuery,
    *,
    registered: bool = False,
    result: RegistrationResult | None = None,
    identifier: str = "",
) -> Response:
    result = result or RegistrationResult()
    portal = request.state.auth_portal == SessionPortal.PORTAL
    template = "identity/portal/login/portal_login.html" if portal else "identity/storefront/login/login.html"
    submit_route = "portal_password_login" if portal else "storefront_password_login"
    return_url = None
    if not portal:
        return_url = (
            _valid_storefront_return_url(request, result.return_url)
            if result.login
            else _requested_return_url(request, options.return_url)
        )
    query = {"return_url": return_url} if return_url else {}
    form_action = request.url_for(submit_route).path
    if query:
        form_action += "?" + urlencode(query)
    return templates.TemplateResponse(
        request,
        template,
        {
            "registered": registered,
            "result": result,
            "identifier": identifier,
            "portal": portal,
            "form_action": form_action,
            "return_query": "?" + urlencode(query) if query else "",
            "google_query": urlencode({"login": "1", **query}),
            "password_changed": options.password_changed == "1",
            "self_locked": options.locked == "1",
            "role_changed": options.role_changed == "1",
        },
        status_code=result.status,
        headers=_ORIGIN_FORM_HEADERS,
    )


async def _password_login(
    request: Request, options: schemas.LoginQuery, body: schemas.LoginForm, session_factory: SessionFactoryDep
) -> Response:
    portal = request.state.auth_portal
    home = (
        request.url_for("portal_home").path
        if portal == SessionPortal.PORTAL
        else _requested_return_url(request, options.return_url) or request.url_for("root").path
    )
    if request.state.auth_session:
        return _redirect(home)
    try:
        result = await sessions.login_with_password(
            session_factory, body.identifier, body.password, portal, request.client.host if request.client else "unknown"
        )
    except RedisError:
        result = RegistrationResult(message="Dịch vụ đăng nhập tạm thời không khả dụng.", status=503)
    if not result.session_token:
        return _login_page(request, options, result=result, identifier=body.identifier[:255])
    response = _redirect(home)
    _set_session_cookie(response, portal, result.session_token)
    return response


async def _logout(request: Request, session_factory: SessionFactoryDep) -> Response:
    portal = request.state.auth_portal
    name = _SESSION_COOKIES[portal]
    await sessions.logout(session_factory, request.cookies.get(name), portal)
    response = (
        _redirect(request.url_for("portal_login").path) if portal == SessionPortal.PORTAL else _home(request)
    )
    response.delete_cookie(name, **_COOKIE_FLAGS)
    return response
