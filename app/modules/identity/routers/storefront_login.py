import logging
from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep

from ..services import registration
from .. import schemas
from ._auth import _login_page, _password_login
from ._web import (
    _browser_cookie,
    _redirect,
    _requested_return_url,
)

logger = logging.getLogger(__package__)
router = APIRouter(prefix="/login", tags=["identity:auth"])


@router.get("", response_class=HTMLResponse, name="storefront_login")
# UC-01 Đăng ký tài khoản — Main 8; 1b.5 (specs/use-cases/identity/UC-01-register-account.md)
async def storefront_login_form(
    request: Request, options: Annotated[schemas.LoginQuery, Query()], session_factory: SessionFactoryDep
) -> Response:
    if request.state.auth_session is not None:
        return _redirect(_requested_return_url(request, options.return_url) or request.url_for("root").path)

    browser = _browser_cookie(request)
    registered = False
    if browser:
        try:
            registered = await registration.consume_registration_success(session_factory, browser)
        except Exception as exc:
            logger.warning("Registration success notice unavailable (%s)", type(exc).__name__)
    return _login_page(request, options, registered=registered)


@router.post("", response_class=HTMLResponse, name="storefront_password_login")
async def password_login(
    request: Request,
    options: Annotated[schemas.LoginQuery, Query()],
    body: Annotated[schemas.LoginForm, Form()],
    session_factory: SessionFactoryDep,
) -> Response:
    return await _password_login(request, options, body, session_factory)
