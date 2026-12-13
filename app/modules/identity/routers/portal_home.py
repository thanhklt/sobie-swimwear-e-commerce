from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from ..services import admin
from ..schemas import AdminOverviewQuery, AuthenticatedSession, Role
from ._web import _ROLE_LABELS, _protected_page

Internal = Annotated[
    AuthenticatedSession, Depends(require_roles(Role.ADMIN, Role.EMPLOYEE, login_route="portal_login"))
]
router = APIRouter(prefix="/portal", tags=["identity:admin"])


@router.get("", response_class=HTMLResponse)
async def portal_home(
    request: Request,
    actor: Internal,
    session_factory: SessionFactoryDep,
    query: Annotated[AdminOverviewQuery, Query()],
) -> Response:
    is_admin = actor.role == Role.ADMIN
    return _protected_page(
        request,
        "identity/portal/overview/overview.html",
        {
            "role_label": _ROLE_LABELS[actor.role],
            "management_route": "admin_accounts" if is_admin else "employee_customers",
            "management_label": "Quản lý tài khoản" if is_admin else "Quản lý khách hàng",
            "overview": await admin.account_overview(
                session_factory, role=None if query.role == "all" else Role(query.role),
            )
            if is_admin
            else None,
            "overview_role": query.role,
            "labels": _ROLE_LABELS,
        },
    )
