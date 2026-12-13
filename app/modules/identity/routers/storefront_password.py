from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from .. import schemas
from ..schemas import AuthenticatedSession, Role
from ._account import _password_form, _save_password

Customer = Annotated[
    AuthenticatedSession, Depends(require_roles(Role.CUSTOMER, login_route="storefront_login"))
]
router = APIRouter(prefix="/account/password", tags=["identity:account"])


@router.get("", response_class=HTMLResponse)
async def customer_password_form(
    request: Request, session_factory: SessionFactoryDep, actor: Customer
) -> Response:
    return await _password_form(request, actor, session_factory)


@router.post("", response_class=HTMLResponse)
async def customer_password_save(
    request: Request,
    body: Annotated[schemas.PasswordForm, Form()],
    session_factory: SessionFactoryDep,
    actor: Customer,
) -> Response:
    return await _save_password(request, body, actor, session_factory)
