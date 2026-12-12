from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from ..services import admin
from ..schemas import AuthenticatedSession, Role
from ._web import _protected_page

Admin = Annotated[AuthenticatedSession, Depends(require_roles(Role.ADMIN, login_route="portal_login"))]
router = APIRouter(prefix="/portal/identity/roles", tags=["identity:admin"])


@router.get("", response_class=HTMLResponse)
async def admin_roles(request: Request, session_factory: SessionFactoryDep, actor: Admin) -> Response:
    return _protected_page(
        request,
        "identity/portal/roles/roles.html",
        {
            "roles": await admin.list_roles(session_factory),
        },
    )
