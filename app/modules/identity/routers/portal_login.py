from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep

from .. import schemas
from ._auth import _login_page, _password_login
from ._web import (
    _redirect,
)

router = APIRouter(prefix="/portal/identity/login", tags=["identity:auth"])


@router.get("", response_class=HTMLResponse)
async def portal_login(request: Request, options: Annotated[schemas.LoginQuery, Query()]) -> Response:
    if request.state.auth_session:
        return _redirect(request.url_for("portal_home").path)
    return _login_page(request, options)


@router.post("", response_class=HTMLResponse, name="portal_password_login")
async def password_login(
    request: Request,
    options: Annotated[schemas.LoginQuery, Query()],
    body: Annotated[schemas.LoginForm, Form()],
    session_factory: SessionFactoryDep,
) -> Response:
    return await _password_login(request, options, body, session_factory)
