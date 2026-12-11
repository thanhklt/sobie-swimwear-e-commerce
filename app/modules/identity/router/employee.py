"""Trang Nhân viên: sửa hồ sơ Khách hàng và chỉ xem hồ sơ Nhân viên."""

from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from ..schemas import (
    AccountFormError,
    AccountParams,
    AccountStatus,
    AccountStatusFilter,
    EmployeeAccountListQuery,
    PROFILE_FIELDS,
    Role,
)
from ..service import AccountService, AdminAccountService
from ._web import AccountServiceDep, AdminServiceDep, Employee, _protected_page, _redirect, _ROLE_LABELS
from .account import _account_form, _get_account, _profile_submission

router = APIRouter(prefix="/portal")

_STATUS_FILTERS: dict[AccountStatusFilter, AccountStatus | None] = {
    "all": None,
    "active": AccountStatus.ACTIVE,
    "locked": AccountStatus.LOCKED,
}


def _clean_list_query(q: str = "", page_raw: str = "1", status_raw: str = "all", selected: str = "") -> EmployeeAccountListQuery:
    status: AccountStatusFilter = status_raw if status_raw in _STATUS_FILTERS else "all"  # type: ignore[assignment]
    try:
        page = max(1, min(int(page_raw), 1_000_000))
    except ValueError:
        page = 1
    return EmployeeAccountListQuery(
        q=q.replace("\x00", "").strip()[:255],
        page=page,
        status=status,
        selected=selected.strip(),
    )


async def _account_list(
    request: Request,
    service: AdminAccountService,
    query: EmployeeAccountListQuery,
    role: Role,
    *,
    edit_account_key: UUID | None = None,
    edit_values: dict | None = None,
    edit_error: AccountFormError | None = None,
) -> Response:
    page = max(1, min(query.page, 1_000_000))
    q = query.q.replace('\x00', '').strip()[:255]
    status_filter = _STATUS_FILTERS[query.status]
    accounts, has_next = await service.search_accounts(roles=(role,), search=q, page=page, status=status_filter)
    is_customer = role == Role.CUSTOMER
    group = "customers" if is_customer else "employees"
    list_url = request.url_for("employee_customers" if is_customer else "employee_accounts").path
    account_keys = {str(a["key"]) for a in accounts}
    requested_selected = str(edit_account_key) if edit_account_key else query.selected.strip()

    result: dict[str, str] = {}
    if is_customer and request.method == "GET" and requested_selected:
        if request.query_params.get("saved") == "1":
            result["saved"] = "1"
        elif request.query_params.get("lock") in ("locked", "unlocked"):
            result["lock"] = request.query_params["lock"]
    if result:
        try:
            requested_selected = str(UUID(requested_selected))
        except ValueError:
            result.clear()
        else:
            if requested_selected not in account_keys:
                detail_url = request.url_for("employee_customer", account_key=requested_selected).path
                detail_query = urlencode({"q": q, "status": query.status, "page": page, **result})
                return _redirect(f"{detail_url}?{detail_query}")

    selected_key = requested_selected if requested_selected in account_keys else (str(accounts[0]["key"]) if accounts else "")
    summary = await service.account_status_summary(roles=(role,))
    return _protected_page(request, "identity/employee/accounts.html", {
        "accounts": accounts, "has_next": has_next, "page": page, "q": q,
        "status_filter": query.status, "summary": summary, "fields": PROFILE_FIELDS,
        "list_url": list_url, "selected_key": selected_key,
        "saved": "saved" in result, "locked": result.get("lock") == "locked",
        "unlocked": result.get("lock") == "unlocked",
        "edit_account_key": str(edit_account_key) if edit_account_key else "",
        "edit_values": edit_values or {},
        "edit_error": edit_error,
        "group": group, "active_nav": group, "labels": _ROLE_LABELS,
    }, 400 if edit_error else 200)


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
    is_customer = role == Role.CUSTOMER
    group = "customers" if is_customer else "employees"
    list_url = request.url_for("employee_customers" if is_customer else "employee_accounts").path
    params = request.query_params
    if is_customer and any(field in params for field in ("q", "status", "page")):
        list_query = _clean_list_query(
            q=params.get("q", ""),
            status_raw=params.get("status", "all"),
            page_raw=params.get("page", "1"),
        )
        list_url += "?" + urlencode(list_query.model_dump(include={"q", "status", "page"}))
    return _protected_page(request, "identity/employee/account.html", {
        "account": account, "fields": PROFILE_FIELDS, "group": group, "active_nav": group,
        "list_url": list_url, "saved": is_customer and params.get("saved") == "1",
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
    form = await request.form()
    from_customers = form.get("source") == "customers"
    list_query = _clean_list_query(
        q=str(form.get("q", "")),
        page_raw=str(form.get("page", "1")),
        status_raw=str(form.get("status", "all")),
        selected=str(params.account_key),
    )
    fields, _ = await _profile_submission(request, include_role=True)
    try:
        await admin_service.edit_managed_account(actor, params.account_key, fields)
    except AccountFormError as error:
        if from_customers:
            return await _account_list(
                request, admin_service, list_query, Role.CUSTOMER,
                edit_account_key=params.account_key, edit_values=account | fields, edit_error=error,
            )
        return _account_form(
            request, title="Sửa hồ sơ khách hàng", account=account,
            values=account | fields, error=error, email_readonly=True,
        )
    if from_customers:
        query_str = urlencode({
            "selected": str(params.account_key),
            "saved": "1",
            "status": list_query.status,
            "q": list_query.q,
            "page": list_query.page,
        })
        return _redirect(f"{request.url_for('employee_customers').path}?{query_str}")
    return _redirect(request.url_for("employee_customer", account_key=params.account_key).path + "?saved=1")
