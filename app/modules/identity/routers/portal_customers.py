from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from ..services import admin
from .. import schemas
from ..errors import AccountFormError
from ..schemas import (
    AccountParams,
    AuthenticatedSession,
    EmployeeAccountListQuery,
    Role,
)
from ._account import _account_form, _get_account
from ._employee import _account_list, _account_page
from ._web import _redirect

Employee = Annotated[AuthenticatedSession, Depends(require_roles(Role.EMPLOYEE, login_route="portal_login"))]
router = APIRouter(prefix="/portal/identity/customers")


@router.get("", response_class=HTMLResponse)
async def employee_customers(
    request: Request,
    session_factory: SessionFactoryDep,
    actor: Employee,
    query: Annotated[EmployeeAccountListQuery, Query()],
) -> Response:
    return await _account_list(request, session_factory, query, Role.CUSTOMER)


@router.get("/{account_key}", response_class=HTMLResponse)
async def employee_customer(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    session_factory: SessionFactoryDep,
    actor: Employee,
    params: Annotated[AccountParams, Path()],
) -> Response:
    return await _account_page(request, options, session_factory, params.account_key, Role.CUSTOMER)


@router.get("/{account_key}/edit", response_class=HTMLResponse)
async def employee_customer_edit(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    session_factory: SessionFactoryDep,
    actor: Employee,
    params: Annotated[AccountParams, Path()],
) -> Response:
    account = await _get_account(session_factory, params.account_key, role=Role.CUSTOMER)
    return _account_form(
        request,
        options.saved,
        title="Sửa hồ sơ khách hàng",
        account=account,
        values=account,
        email_readonly=True,
    )


@router.post("/{account_key}/edit", response_class=HTMLResponse)
async def employee_customer_save(
    request: Request,
    body: Annotated[schemas.ProfileForm, Form()],
    session_factory: SessionFactoryDep,
    actor: Employee,
    params: Annotated[AccountParams, Path()],
) -> Response:
    account = await _get_account(session_factory, params.account_key, role=Role.CUSTOMER)
    form = body.model_dump(exclude_none=True)
    from_customers = form.get("source") == "customers"
    list_query = EmployeeAccountListQuery.from_navigation(
        q=str(form.get("q", "")),
        page_raw=str(form.get("page", "1")),
        status_raw=str(form.get("status", "all")),
        selected=str(params.account_key),
    )
    fields, _ = body.submission(include_role=True)
    try:
        await admin.edit_managed_account(session_factory, actor, params.account_key, fields)
    except AccountFormError as error:
        if from_customers:
            return await _account_list(
                request,
                session_factory,
                list_query,
                Role.CUSTOMER,
                edit_account_key=params.account_key,
                edit_values=account | fields,
                edit_error=error,
            )
        return _account_form(
            request,
            title="Sửa hồ sơ khách hàng",
            account=account,
            values=account | fields,
            error=error,
            email_readonly=True,
        )
    if from_customers:
        query_str = urlencode(
            {
                "selected": str(params.account_key),
                "saved": "1",
                "status": list_query.status,
                "q": list_query.q,
                "page": list_query.page,
            }
        )
        return _redirect(f"{request.url_for('employee_customers').path}?{query_str}")
    return _redirect(request.url_for("employee_customer", account_key=params.account_key).path + "?saved=1")
