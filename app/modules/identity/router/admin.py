"""Endpoint portal để xem, tạo, sửa và khóa tài khoản."""

import logging
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.error.exceptions import SessionAccessError
from app.security.session import PORTAL_SESSION_COOKIE
from app.shared.web.rendering import templates

from ..schemas import AdminOverviewQuery, AccountFormError, AccountGroup, AccountListQuery, AccountStatus, AuthenticatedSession, PROFILE_FIELDS, Role
from ..service import AccountService, AdminAccountService
from ._web import (
    _COOKIE_FLAGS,
    _NO_STORE,
    _ROLE_LABELS,
    _protected_page,
    _redirect,
    AccountServiceDep,
    Admin,
    AdminServiceDep,
    Internal,
)
from .account import _account_form, _get_account, _profile_submission

router = APIRouter(tags=["identity:admin"])
logger = logging.getLogger(__package__)
_ACCOUNT_GROUP_ROLES: dict[AccountGroup, tuple[Role, ...]] = {
    "all": tuple(Role),
    "employees": (Role.EMPLOYEE, Role.ADMIN),
    "customers": (Role.CUSTOMER,),
}


@router.get("/portal", response_class=HTMLResponse)
async def portal_home(request: Request, actor: Internal, admin_service: AdminServiceDep,
                      query: Annotated[AdminOverviewQuery, Query()]) -> Response:
    is_admin = actor.role == Role.ADMIN
    return _protected_page(request, "identity/admin/overview.html", {
        "role_label": _ROLE_LABELS[actor.role],
        "management_route": "admin_accounts" if is_admin else "employee_customers",
        "management_label": "Quản lý tài khoản" if is_admin else "Quản lý khách hàng",
        "overview": await admin_service.account_overview(
            role=None if query.role == "all" else Role(query.role),
        ) if is_admin else None,
        "overview_role": query.role,
        "labels": _ROLE_LABELS,
    })


async def _account_list(
    request: Request, admin_service: AdminAccountService, account_service: AccountService, *,
    query: AccountListQuery, error: AccountFormError | None = None, edit_values: dict | None = None,
) -> Response:
    q = query.q.replace('\x00', '').strip()[:255]
    page = max(1, min(query.page, 1000000))
    roles = _ACCOUNT_GROUP_ROLES[query.group]
    if query.role_filter != "all":
        selected_roles = _ACCOUNT_GROUP_ROLES["employees"] if query.role_filter == "internal" else (Role(query.role_filter),)
        roles = tuple(role for role in roles if role in selected_roles)
    status = None if query.status == "all" else AccountStatus(query.status.upper())
    if query.selected is not None and "page" not in request.query_params:
        page = await admin_service.account_page(
            key=query.selected, roles=roles, search=q, status=status, sort=query.sort,
        ) or page
    total = await admin_service.count_accounts(roles=roles, search=q, status=status)
    pages = (total + 19) // 20
    page = min(page, max(1, pages))
    accounts, has_next = await admin_service.search_accounts(
        roles=roles, search=q, page=page, status=status, sort=query.sort,
    )
    params: dict[str, str | int] = {"group": query.group, "q": q, "page": page}
    for field, default in (("role_filter", "all"), ("status", "all"), ("sort", "name_asc")):
        value = getattr(query, field)
        if value != default:
            params[field] = value
    list_url = request.url_for("admin_accounts").path
    for account in accounts:
        account["select_url"] = list_url + "?" + urlencode(params | {"selected": str(account["key"])})
    selected = next((account for account in accounts if account["key"] == query.selected), None)
    if query.selected is not None and selected is None:
        selected = await account_service.get_account_details(query.selected)
    selected_url = list_url + "?" + urlencode(params | {"selected": str(selected["key"])}) if selected else list_url
    return _protected_page(request, "identity/admin/accounts.html", {
        "accounts": accounts, "has_next": has_next, "page": page, "q": q,
        "labels": _ROLE_LABELS, "group": query.group, "total": total,
        "role_filter": query.role_filter if query.role_filter != "all" else {"customers": "customer", "employees": "internal"}.get(query.group, "all"),
        "status_filter": query.status, "sort": query.sort,
        "selected_account": selected, "values": edit_values if edit_values is not None else selected,
        "fields": PROFILE_FIELDS, "cancel_url": selected_url,
        "edit_query": urlencode(params | {"source": "accounts", "selected": str(selected["key"])}) if selected else "",
        "page_links": [(number, list_url + "?" + urlencode(params | {"page": number})) for number in range(max(1, page - 2), min(pages, page + 2) + 1)],
        "previous_url": list_url + "?" + urlencode(params | {"page": page - 1}),
        "next_url": list_url + "?" + urlencode(params | {"page": page + 1}),
        "notice": request.query_params.get("notice", ""), "error": error,
        "saved": request.query_params.get("saved") == "1" and error is None,
    }, 400 if error else 200)


@router.get("/portal/accounts", response_class=HTMLResponse)
async def admin_accounts(request: Request, admin_service: AdminServiceDep, account_service: AccountServiceDep,
                         actor: Admin, query: Annotated[AccountListQuery, Query()]) -> Response:
    return await _account_list(request, admin_service, account_service, query=query)


@router.get("/portal/roles", response_class=HTMLResponse)
async def admin_roles(request: Request, admin_service: AdminServiceDep, actor: Admin) -> Response:
    return _protected_page(request, "identity/admin/roles.html", {
        "roles": await admin_service.list_roles(),
    })


@router.get("/portal/accounts/new", response_class=HTMLResponse)
async def new_account_form(request: Request, actor: Admin) -> Response:
    return _account_form(request, title="Tạo tài khoản", account={}, values={}, roles=list(Role), creating=True)


@router.post("/portal/accounts/new", response_class=HTMLResponse)
async def create_account(request: Request, admin_service: AdminServiceDep, actor: Admin) -> Response:
    fields, password = await _profile_submission(request, include_role=True)
    try:
        await admin_service.create_managed_account(actor, fields, password)
    except AccountFormError as error:
        return _account_form(request, title="Tạo tài khoản", account={}, values=fields,
                             roles=list(Role), creating=True, error=error)
    group = "customers" if fields.get("role") == Role.CUSTOMER else "employees"
    destination = request.url_for("admin_accounts").path + f"?group={group}&notice=created"
    if request.headers.get("HX-Request") == "true":
        response = Response(headers=_NO_STORE | {"HX-Redirect": destination})
    else:
        response = _redirect(destination)
    response.headers["Vary"] = "HX-Request"
    return response


def _edit_account_page(request: Request, account: dict, values: dict, error: AccountFormError | None = None) -> Response:
    roles = () if account["role"] == Role.CUSTOMER else (Role.EMPLOYEE, Role.ADMIN)
    return _account_form(request, title="Sửa tài khoản", account=account, values=values, roles=roles, error=error)


@router.get("/portal/accounts/{account_key}/edit", response_class=HTMLResponse)
async def edit_account_form(request: Request, account_service: AccountServiceDep, account_key: UUID, actor: Admin) -> Response:
    account = await _get_account(account_service, account_key)
    return _edit_account_page(request, account, account)


@router.post("/portal/accounts/{account_key}/edit", response_class=HTMLResponse)
async def save_account_edit(request: Request, admin_service: AdminServiceDep, account_service: AccountServiceDep,
                            account_key: UUID, actor: Admin, query: Annotated[AccountListQuery, Query()]) -> Response:
    from_accounts = request.query_params.get("source") == "accounts"
    query = query.model_copy(update={"selected": account_key})
    fields, _ = await _profile_submission(request, include_role=True)
    try:
        changed_role = await admin_service.edit_managed_account(actor, account_key, fields)
    except AccountFormError as error:
        if from_accounts:
            return await _account_list(request, admin_service, account_service, query=query, error=error, edit_values=fields)
        account = await _get_account(account_service, account_key)
        return _edit_account_page(request, account, account | fields, error)
    except SessionAccessError:
        raise
    except Exception as error:
        logger.warning("Managed account update failed (%s)", type(error).__name__)
        return templates.TemplateResponse(
            request,
            "error.html",
            {
                "title": "Cập nhật không thành công.",
                "message": "Vui lòng thử lại.",
                "link_path": request.url_for("admin_accounts").path + "?" + urlencode(query.model_dump(mode="json", exclude_none=True))
                    if from_accounts else request.url_for("edit_account_form", account_key=account_key).path,
                "link_label": "Quay lại trang sửa tài khoản",
            },
            status_code=500,
            headers=_NO_STORE,
        )
    if changed_role and account_key == actor.account_key:
        response = _redirect(request.url_for("portal_login").path + "?role_changed=1")
        response.delete_cookie(PORTAL_SESSION_COOKIE, **_COOKIE_FLAGS)
        return response
    if from_accounts:
        params = query.model_dump(mode="json", exclude_none=True) | {"saved": "1"}
        return _redirect(request.url_for("admin_accounts").path + "?" + urlencode(params))
    return _redirect(request.url_for("edit_account_form", account_key=account_key).path + "?saved=1")


async def _lock_action(
    request: Request, account_key: UUID, actor: AuthenticatedSession,
    admin_service: AdminAccountService, account_service: AccountService, *, locked: bool,
) -> Response:
    form = await request.form()
    is_admin = actor.role == Role.ADMIN
    from_accounts = is_admin and form.get("source") == "accounts"
    from_customers = not is_admin and form.get("source") == "customers"
    query: dict[str, str | int] = {}
    if from_accounts:
        submitted_group = str(form.get("group", "all"))
        group: AccountGroup = "all"
        if submitted_group == "customers":
            group = "customers"
        elif submitted_group == "employees":
            group = "employees"
        q = str(form.get("q", "")).replace('\x00', '').strip()[:255]
        try:
            page = max(1, min(int(str(form.get("page", "1"))), 1000000))
        except ValueError:
            page = 1
        destination = request.url_for("admin_accounts").path
        query = {"group": group, "q": q, "page": page}
        for field in ("role_filter", "status", "sort"):
            if field in form:
                query[field] = str(form[field])
        if form.get("view") == "accounts":
            query["selected"] = str(account_key)
        try:
            list_query = AccountListQuery.model_validate(query)
        except ValidationError as error:
            raise RequestValidationError(error.errors()) from error
    elif from_customers:
        submitted_status = str(form.get("status", "all"))
        status_val = submitted_status if submitted_status in ("all", "active", "locked") else "all"
        q = str(form.get("q", "")).replace('\x00', '').strip()[:255]
        try:
            page = max(1, min(int(str(form.get("page", "1"))), 1000000))
        except ValueError:
            page = 1
        destination = request.url_for("employee_customers").path
        query = {"selected": str(account_key), "status": status_val, "q": q, "page": page}
    else:
        route = "edit_account_form" if is_admin else "employee_customer"
        destination = request.url_for(route, account_key=account_key).path

    if form.get("confirm") != "yes":
        return _redirect(f"{destination}?{urlencode(query)}" if query else destination)
    try:
        await admin_service.set_account_lock(actor, account_key, locked=locked)
    except AccountFormError as error:
        if from_accounts:
            return await _account_list(request, admin_service, account_service,
                                       query=list_query.model_copy(update={"selected": account_key}), error=error)
        account = await _get_account(account_service, account_key)
        return _edit_account_page(request, account, account, error)
    if locked and actor.account_key == account_key:
        response = _redirect(request.url_for("portal_login").path + "?locked=1")
        response.delete_cookie(PORTAL_SESSION_COOKIE, **_COOKIE_FLAGS)
        return response
    query["lock"] = "locked" if locked else "unlocked"
    return _redirect(f"{destination}?{urlencode(query)}")


@router.post("/portal/accounts/{account_key}/lock")
async def lock_account(request: Request, admin_service: AdminServiceDep, account_service: AccountServiceDep, account_key: UUID, actor: Internal) -> Response:
    return await _lock_action(request, account_key, actor, admin_service, account_service, locked=True)


@router.post("/portal/accounts/{account_key}/unlock")
async def unlock_account(request: Request, admin_service: AdminServiceDep, account_service: AccountServiceDep, account_key: UUID, actor: Internal) -> Response:
    return await _lock_action(request, account_key, actor, admin_service, account_service, locked=False)
