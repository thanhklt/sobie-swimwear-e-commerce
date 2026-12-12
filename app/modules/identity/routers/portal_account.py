from typing import Annotated

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.security.session import require_roles

from ..services import accounts
from .. import schemas
from ..errors import AccountFormError
from ..schemas import PROFILE_FIELDS, AuthenticatedSession, Role
from ._account import _get_account
from ._web import _ROLE_LABELS, _protected_page, _redirect

Internal = Annotated[
    AuthenticatedSession, Depends(require_roles(Role.ADMIN, Role.EMPLOYEE, login_route="portal_login"))
]
router = APIRouter(prefix="/portal/identity/account", tags=["identity:account"])
_CUSTOMER_PROFILE_FIELDS = {
    field: PROFILE_FIELDS[field]
    for field in ("name", "date_of_birth", "phone_number", "house_number", "ward", "city")
}


def _portal_account_page(
    request: Request,
    saved: str = "",
    *,
    account: dict,
    values: dict,
    error: AccountFormError | None = None,
) -> Response:
    return _protected_page(
        request,
        "identity/portal/account/portal_account.html",
        {
            "account": account,
            "values": values,
            "fields": _CUSTOMER_PROFILE_FIELDS,
            "labels": _ROLE_LABELS,
            "active_nav": "account",
            "error": error,
            "saved": request.method == "GET" and error is None and saved == "1",
        },
        400 if error else 200,
    )


@router.get("", name="portal_account", response_class=HTMLResponse)
# UC-07 Sửa tài khoản — 1c (specs/use-cases/identity/UC-07-edit-account.md)
async def portal_account(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    session_factory: SessionFactoryDep,
    actor: Internal,
) -> Response:
    account = await _get_account(session_factory, actor.account_key)
    return _portal_account_page(request, options.saved, account=account, values=account)


@router.post("", name="portal_account_save", response_class=HTMLResponse)
# UC-07 Sửa tài khoản — 1c, E1, E2 (specs/use-cases/identity/UC-07-edit-account.md)
async def save_portal_account(
    request: Request,
    body: Annotated[schemas.ProfileForm, Form()],
    session_factory: SessionFactoryDep,
    actor: Internal,
) -> Response:
    fields, _ = body.submission()
    try:
        await accounts.update_own_portal_profile(session_factory, actor, fields)
    except AccountFormError as error:
        account = await _get_account(session_factory, actor.account_key)
        return _portal_account_page(request, account=account, values=fields, error=error)
    return _redirect(request.url_for("portal_account").path + "?saved=1")
