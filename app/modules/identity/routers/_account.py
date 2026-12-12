from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import Response

from app.database.dependencies import SessionFactoryDep
from app.error.exceptions import SessionAccessError

from ..services import accounts
from .. import schemas
from ..errors import AccountFormError
from ..schemas import PROFILE_FIELDS, AuthenticatedSession, Role, SessionPortal
from ._web import (
    _COOKIE_FLAGS,
    _NO_STORE,
    _ROLE_LABELS,
    _SESSION_COOKIES,
    _protected_page,
    _redirect,
)


async def _get_account(
    session_factory: SessionFactoryDep, key: UUID, *, customers_only: bool = False, role: Role | None = None
):
    account = await accounts.get_account_details(session_factory, key, customers_only=customers_only, role=role)
    if account is None:
        raise HTTPException(status_code=404, headers=_NO_STORE)
    return account


def _account_form(
    request: Request,
    saved: str = "",
    *,
    title: str,
    account: dict,
    values: dict,
    roles=(),
    creating: bool = False,
    email_readonly: bool = False,
    error: AccountFormError | None = None,
) -> Response:
    modal = creating and request.headers.get("HX-Request") == "true"
    template = (
        "identity/portal/accounts/_account_form_fields.html"
        if modal
        else "identity/portal/accounts/_account_form.html"
    )
    response = _protected_page(
        request,
        template,
        {
            "title": title,
            "account": account,
            "values": values,
            "fields": PROFILE_FIELDS,
            "roles": roles,
            "labels": _ROLE_LABELS,
            "creating": creating,
            "email_readonly": email_readonly,
            "saved": request.method == "GET" and error is None and saved == "1",
            "error": error,
            "modal": modal,
        },
        400 if error else 200,
    )
    if creating:
        response.headers["Vary"] = "HX-Request"
    return response


def _password_page(request: Request, error: AccountFormError | None = None) -> Response:
    return _protected_page(
        request, "identity/_common/password.html", {"error": error}, 400 if error else 200
    )


async def _password_form(
    request: Request, actor: AuthenticatedSession, session_factory: SessionFactoryDep
) -> Response:
    account = await _get_account(session_factory, actor.account_key)
    if not account["has_password"]:
        raise SessionAccessError(status_code=403)
    return _password_page(request)


async def _save_password(
    request: Request, body: schemas.PasswordForm, actor: AuthenticatedSession, session_factory: SessionFactoryDep
) -> Response:
    form = body.model_dump(exclude_none=True)
    portal = request.state.auth_portal
    try:
        await accounts.change_password(
            session_factory, actor,
            portal,
            str(form.get("current_password", "")),
            str(form.get("password", "")),
            str(form.get("password_confirmation", "")),
        )
    except AccountFormError as error:
        return _password_page(request, error)
    route = "portal_login" if portal == SessionPortal.PORTAL else "storefront_login"
    response = _redirect(request.url_for(route).path + "?password_changed=1")
    response.delete_cookie(_SESSION_COOKIES[portal], **_COOKIE_FLAGS)
    return response
