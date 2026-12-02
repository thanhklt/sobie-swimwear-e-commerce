"""Trang Nhân viên: sửa hồ sơ Khách hàng và chỉ xem hồ sơ Nhân viên."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from ..schemas import AccountFormError, AccountParams, EmployeeAccountListQuery, PROFILE_FIELDS, Role
from ..service import AccountService, AdminAccountService
from ._web import AccountServiceDep, AdminServiceDep, Employee, _protected_page, _redirect, _ROLE_LABELS
from .account import _account_form, _get_account, _profile_submission

router = APIRouter(prefix="/portal")


async def _account_list(request: Request, service: AdminAccountService, query: EmployeeAccountListQuery, role: Role) -> Response:
    page = max(1, min(query.page, 1_000_000))
    q = query.q.replace('\x00', '').strip()[:255]
    accounts, has_next = await service.search_accounts(roles=(role,), search=q, page=page)
    group = "customers" if role == Role.CUSTOMER else "employees"
    return _protected_page(request, "identity/employee/accounts.html", {
        "accounts": accounts, "has_next": has_next, "page": page, "q": q,
        "group": group, "active_nav": group, "labels": _ROLE_LABELS,
    })


@router.get("/customers", response_class=HTMLResponse)
async def employee_customers(request: Request, admin_service: AdminServiceDep, actor: Employee,
                             query: Annotated[EmployeeAccountListQuery, Query()]) -> Response:
    return await _account_list(request, admin_service, query, Role.CUSTOMER)


@router.get("/employees", response_class=HTMLResponse)
async def employee_accounts(request: Request, admin_service: AdminServiceDep, actor: Employee,
                            query: Annotated[EmployeeAccountListQuery, Query()]) -> Response:
    return await _account_list(request, admin_service, query, Role.EMPLOYEE)


async def _account_page(request: Request, service: AccountService, key: UUID, role: Role) -> Response:
    account = await _get_account(service, key, role=role)
    group = "customers" if role == Role.CUSTOMER else "employees"
    return _protected_page(request, "identity/employee/account.html", {
        "account": account, "fields": PROFILE_FIELDS, "group": group, "active_nav": group,
        "saved": role == Role.CUSTOMER and request.query_params.get("saved") == "1",
    })


@router.get("/customers/{account_key}", response_class=HTMLResponse)
async def employee_customer(request: Request, account_service: AccountServiceDep, actor: Employee,
                            params: Annotated[AccountParams, Path()]) -> Response:
    return await _account_page(request, account_service, params.account_key, Role.CUSTOMER)


@router.get("/employees/{account_key}", response_class=HTMLResponse)
async def employee_account(request: Request, account_service: AccountServiceDep, actor: Employee,
                           params: Annotated[AccountParams, Path()]) -> Response:
    return await _account_page(request, account_service, params.account_key, Role.EMPLOYEE)


@router.get("/customers/{account_key}/edit", response_class=HTMLResponse)
async def employee_customer_edit(request: Request, account_service: AccountServiceDep, actor: Employee,
                                 params: Annotated[AccountParams, Path()]) -> Response:
    account = await _get_account(account_service, params.account_key, role=Role.CUSTOMER)
    return _account_form(request, title="Sửa hồ sơ khách hàng", account=account, values=account, email_readonly=True)


@router.post("/customers/{account_key}/edit", response_class=HTMLResponse)
async def employee_customer_save(request: Request, admin_service: AdminServiceDep, account_service: AccountServiceDep,
                                 actor: Employee, params: Annotated[AccountParams, Path()]) -> Response:
    account = await _get_account(account_service, params.account_key, role=Role.CUSTOMER)
    fields, _ = await _profile_submission(request, include_role=True)
    try:
        await admin_service.edit_managed_account(actor, params.account_key, fields)
    except AccountFormError as error:
        return _account_form(
            request, title="Sửa hồ sơ khách hàng", account=account,
            values=account | fields, error=error, email_readonly=True,
        )
    return _redirect(request.url_for("employee_customer", account_key=params.account_key).path + "?saved=1")
