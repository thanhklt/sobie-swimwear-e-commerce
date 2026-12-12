"""Endpoint hồ sơ, đổi mật khẩu và trang storefront tạm thời."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.error.exceptions import SessionAccessError
from app.modules.shopping import facade as shopping_facade

from .. import facade as identity_facade
from ..schemas import AccountFormError, AuthenticatedSession, PROFILE_FIELDS, Role, SessionPortal
from ..service import AccountService

from ._web import (
    _COOKIE_FLAGS,
    _NO_STORE,
    _ROLE_LABELS,
    _SESSION_COOKIES,
    _protected_page,
    _redirect,
    AccountServiceDep,
    Customer,
    Internal,
)

router = APIRouter(tags=["identity:account"])
CustomerAccount = Annotated[dict | None, Depends(identity_facade.load_account_summary)]

_CUSTOMER_PROFILE_FIELDS = {
    field: PROFILE_FIELDS[field]
    for field in ("name", "date_of_birth", "phone_number", "house_number", "ward", "city")
}


def storefront_identity_home(request: Request) -> Response:
    response = _protected_page(request, "identity/account/home.html", {})
    response.headers["Vary"] = "Accept"
    return response


async def _profile_submission(request: Request, *, include_role: bool = False):
    form = await request.form()
    fields = {key: str(form[key]) for key in PROFILE_FIELDS if key in form}
    if include_role and "role" in form:
        fields["role"] = str(form["role"])
    return fields, str(form.get("password", ""))


async def _get_account(account_service: AccountService, key: UUID, *, customers_only: bool = False, role: Role | None = None):
    account = await account_service.get_account_details(key, customers_only=customers_only, role=role)
    if account is None:
        raise HTTPException(status_code=404, headers=_NO_STORE)
    return account


def _account_form(request: Request, *, title: str, account: dict, values: dict, roles=(),
                  creating: bool = False, email_readonly: bool = False,
                  error: AccountFormError | None = None) -> Response:
    modal = creating and request.headers.get("HX-Request") == "true"
    template = "identity/_partials/account_form_fields.html" if modal else "identity/_partials/account_form.html"
    response = _protected_page(request, template, {
        "title": title, "account": account, "values": values, "fields": PROFILE_FIELDS,
        "roles": roles, "labels": _ROLE_LABELS, "creating": creating,
        "email_readonly": email_readonly,
        "saved": request.method == "GET" and error is None and request.query_params.get("saved") == "1",
        "error": error,
        "modal": modal,
    }, 400 if error else 200)
    if creating:
        response.headers["Vary"] = "HX-Request"
    return response


def _customer_profile_page(
    request: Request, *, account: dict, values: dict, editing: bool, error: AccountFormError | None = None,
) -> Response:
    return _protected_page(request, "identity/account/profile.html", {
        "account": account, "values": values, "fields": _CUSTOMER_PROFILE_FIELDS,
        "editing": editing, "saved": not editing and request.query_params.get("saved") == "1",
        "error": error, "active_nav": "account",
    }, 400 if error else 200)


@router.get(
    "/account/profile", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts)],
)
# UC-04 Main 1–2, AC-2 — Hiển thị email ở dạng chỉ xem.
async def customer_profile(request: Request, actor: Customer, account: CustomerAccount) -> Response:
    if account is None:
        raise HTTPException(status_code=404, headers=_NO_STORE)
    return _customer_profile_page(
        request, account=account, values=account, editing=request.query_params.get("edit") == "1",
    )


@router.post(
    "/account/profile", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts)],
)
# UC-04 Main 3–5, E1, E2, AC-2 — Lưu các trường được sửa trên storefront.
async def save_customer_profile(
    request: Request, account_service: AccountServiceDep, actor: Customer, account: CustomerAccount,
) -> Response:
    fields, _ = await _profile_submission(request)
    checkout = request.query_params.get("checkout") == "1" and request.headers.get("accept") == "application/json"
    try:
        saved = await account_service.update_profile(actor, fields, require_complete=checkout)
    except AccountFormError as error:
        if checkout:
            return JSONResponse({"field": error.field, "message": str(error)}, status_code=400, headers=_NO_STORE)
        if account is None:
            raise HTTPException(status_code=404, headers=_NO_STORE)
        return _customer_profile_page(request, account=account, values=fields, editing=True, error=error)
    if checkout:
        return JSONResponse({
            "name": saved["name"],
            "phone": saved["phone_number"],
            "house_number": saved["house_number"],
            "ward": saved["ward"],
            "city": saved["city"],
        }, headers=_NO_STORE)
    return _redirect(request.url_for("customer_profile").path + "?saved=1")


def _portal_account_page(
    request: Request, *, account: dict, values: dict, error: AccountFormError | None = None,
) -> Response:
    return _protected_page(request, "identity/account/portal_account.html", {
        "account": account, "values": values, "fields": _CUSTOMER_PROFILE_FIELDS,
        "labels": _ROLE_LABELS, "active_nav": "account", "error": error,
        "saved": request.method == "GET" and error is None and request.query_params.get("saved") == "1",
    }, 400 if error else 200)


@router.get("/portal/account", name="portal_account", response_class=HTMLResponse)
# UC-07 Sửa tài khoản — 1c (specs/use-cases/identity/UC-07-edit-account.md)
async def portal_account(request: Request, account_service: AccountServiceDep, actor: Internal) -> Response:
    account = await _get_account(account_service, actor.account_key)
    return _portal_account_page(request, account=account, values=account)


@router.post("/portal/account", name="portal_account_save", response_class=HTMLResponse)
# UC-07 Sửa tài khoản — 1c, E1, E2 (specs/use-cases/identity/UC-07-edit-account.md)
async def save_portal_account(request: Request, account_service: AccountServiceDep, actor: Internal) -> Response:
    fields, _ = await _profile_submission(request)
    try:
        await account_service.update_own_portal_profile(actor, fields)
    except AccountFormError as error:
        account = await _get_account(account_service, actor.account_key)
        return _portal_account_page(request, account=account, values=fields, error=error)
    return _redirect(request.url_for("portal_account").path + "?saved=1")


def _password_page(request: Request, error: AccountFormError | None = None) -> Response:
    return _protected_page(request, "identity/account/password.html", {"error": error}, 400 if error else 200)


@router.get("/account/password", response_class=HTMLResponse)
async def customer_password_form(request: Request, account_service: AccountServiceDep, actor: Customer) -> Response:
    return await _password_form(request, actor, account_service)


@router.get("/portal/password", response_class=HTMLResponse)
async def portal_password_form(request: Request, account_service: AccountServiceDep, actor: Internal) -> Response:
    return await _password_form(request, actor, account_service)


async def _password_form(request: Request, actor: AuthenticatedSession, account_service: AccountService) -> Response:
    account = await _get_account(account_service, actor.account_key)
    if not account["has_password"]:
        raise SessionAccessError(status_code=403)
    return _password_page(request)


async def _save_password(request: Request, actor: AuthenticatedSession, account_service: AccountService) -> Response:
    form = await request.form()
    portal = request.state.auth_portal
    try:
        await account_service.change_password(
            actor, portal, str(form.get("current_password", "")),
            str(form.get("password", "")), str(form.get("password_confirmation", "")),
        )
    except AccountFormError as error:
        return _password_page(request, error)
    route = "portal_login" if portal == SessionPortal.PORTAL else "storefront_login"
    response = _redirect(request.url_for(route).path + "?password_changed=1")
    response.delete_cookie(_SESSION_COOKIES[portal], **_COOKIE_FLAGS)
    return response


@router.post("/account/password", response_class=HTMLResponse)
async def customer_password_save(request: Request, account_service: AccountServiceDep, actor: Customer) -> Response:
    return await _save_password(request, actor, account_service)


@router.post("/portal/password", response_class=HTMLResponse)
async def portal_password_save(request: Request, account_service: AccountServiceDep, actor: Internal) -> Response:
    return await _save_password(request, actor, account_service)
