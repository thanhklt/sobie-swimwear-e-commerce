from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from .. import schemas
from ..schemas import (
    AccountParams,
    AuthenticatedSession,
    EmployeeAccountListQuery,
    Role,
)
from ._employee import _account_list, _account_page

Employee = Annotated[AuthenticatedSession, Depends(require_roles(Role.EMPLOYEE, login_route="portal_login"))]
router = APIRouter(prefix="/portal/identity/employees")


@router.get("", response_class=HTMLResponse)
async def employee_accounts(
    request: Request,
    session_factory: SessionFactoryDep,
    actor: Employee,
    query: Annotated[EmployeeAccountListQuery, Query()],
) -> Response:
    return await _account_list(request, session_factory, query, Role.EMPLOYEE)


@router.get("/{account_key}", response_class=HTMLResponse)
async def employee_account(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    session_factory: SessionFactoryDep,
    actor: Employee,
    params: Annotated[AccountParams, Path()],
) -> Response:
    return await _account_page(request, options, session_factory, params.account_key, Role.EMPLOYEE)
