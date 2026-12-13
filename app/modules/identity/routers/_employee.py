from urllib.parse import urlencode
from uuid import UUID

from fastapi import Request
from fastapi.responses import Response

from app.database.dependencies import SessionFactoryDep

from ..services import admin
from .. import schemas
from ..errors import AccountFormError
from ..schemas import (
    PROFILE_FIELDS,
    AccountStatus,
    AccountStatusFilter,
    EmployeeAccountListQuery,
    Role,
)
from ._account import _get_account
from ._web import _ROLE_LABELS, _protected_page, _redirect

_STATUS_FILTERS: dict[AccountStatusFilter, AccountStatus | None] = {
    "all": None,
    "active": AccountStatus.ACTIVE,
    "locked": AccountStatus.LOCKED,
}


async def _account_list(
    request: Request,
    session_factory: SessionFactoryDep,
    query: EmployeeAccountListQuery,
    role: Role,
    *,
    edit_account_key: UUID | None = None,
    edit_values: dict | None = None,
    edit_error: AccountFormError | None = None,
) -> Response:
    page = max(1, min(query.page, 1_000_000))
    q = query.q.replace("\x00", "").strip()[:255]
    status_filter = _STATUS_FILTERS[query.status]
    accounts, has_next = await admin.search_accounts_page(
        session_factory, roles=(role,), search=q, page=page, status=status_filter
    )
    is_customer = role == Role.CUSTOMER
    group = "customers" if is_customer else "employees"
    list_url = request.url_for("employee_customers" if is_customer else "employee_accounts").path
    account_keys = {str(a["key"]) for a in accounts}
    requested_selected = str(edit_account_key) if edit_account_key else query.selected.strip()

    result: dict[str, str] = {}
    if is_customer and request.method == "GET" and requested_selected:
        if query.saved == "1":
            result["saved"] = "1"
        elif query.lock in ("locked", "unlocked"):
            result["lock"] = query.lock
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

    selected_key = (
        requested_selected
        if requested_selected in account_keys
        else (str(accounts[0]["key"]) if accounts else "")
    )
    summary = await admin.account_status_summary(session_factory, roles=(role,))
    return _protected_page(
        request,
        "identity/portal/directory/accounts.html",
        {
            "accounts": accounts,
            "has_next": has_next,
            "page": page,
            "q": q,
            "status_filter": query.status,
            "summary": summary,
            "fields": PROFILE_FIELDS,
            "list_url": list_url,
            "selected_key": selected_key,
            "saved": "saved" in result,
            "locked": result.get("lock") == "locked",
            "unlocked": result.get("lock") == "unlocked",
            "edit_account_key": str(edit_account_key) if edit_account_key else "",
            "edit_values": edit_values or {},
            "edit_error": edit_error,
            "group": group,
            "active_nav": group,
            "labels": _ROLE_LABELS,
        },
        400 if edit_error else 200,
    )


async def _account_page(
    request: Request, options: schemas.AccountQuery, session_factory: SessionFactoryDep, key: UUID, role: Role
) -> Response:
    account = await _get_account(session_factory, key, role=role)
    is_customer = role == Role.CUSTOMER
    group = "customers" if is_customer else "employees"
    list_url = request.url_for("employee_customers" if is_customer else "employee_accounts").path
    params = options.model_dump(exclude_none=True)
    if is_customer and any(field in params for field in ("q", "status", "page")):
        list_query = EmployeeAccountListQuery.from_navigation(
            q=params.get("q", ""),
            status_raw=params.get("status", "all"),
            page_raw=params.get("page", "1"),
        )
        list_url += "?" + urlencode(list_query.model_dump(include={"q", "status", "page"}))
    return _protected_page(
        request,
        "identity/portal/directory/account.html",
        {
            "account": account,
            "fields": PROFILE_FIELDS,
            "group": group,
            "active_nav": group,
            "list_url": list_url,
            "saved": is_customer and params.get("saved") == "1",
        },
    )
