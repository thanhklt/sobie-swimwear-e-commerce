from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.modules.shopping import facade as shopping_facade
from app.security.session import require_roles

from ..services import accounts
from .. import facade as identity_facade
from .. import schemas
from ..errors import AccountFormError
from ..schemas import PROFILE_FIELDS, AuthenticatedSession, Role
from ._web import _NO_STORE, _protected_page, _redirect

Customer = Annotated[
    AuthenticatedSession, Depends(require_roles(Role.CUSTOMER, login_route="storefront_login"))
]
router = APIRouter(prefix="/account/profile", tags=["identity:account"])
CustomerAccount = Annotated[dict | None, Depends(identity_facade.load_account_summary)]

_CUSTOMER_PROFILE_FIELDS = {
    field: PROFILE_FIELDS[field]
    for field in ("name", "date_of_birth", "phone_number", "house_number", "ward", "city")
}


def storefront_identity_home(request: Request) -> Response:
    response = _protected_page(request, "identity/storefront/account/home.html", {})
    response.headers["Vary"] = "Accept"
    return response


def _customer_profile_page(
    request: Request,
    saved: str = "",
    *,
    account: dict,
    values: dict,
    editing: bool,
    error: AccountFormError | None = None,
) -> Response:
    return _protected_page(
        request,
        "identity/storefront/account/profile.html",
        {
            "account": account,
            "values": values,
            "fields": _CUSTOMER_PROFILE_FIELDS,
            "editing": editing,
            "saved": not editing and saved == "1",
            "error": error,
            "active_nav": "account",
        },
        400 if error else 200,
    )


@router.get(
    "",
    response_class=HTMLResponse,
    dependencies=[Depends(shopping_facade.load_header_counts)],
)
# UC-04 Main 1–2, AC-2 — Hiển thị email ở dạng chỉ xem.
async def customer_profile(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    actor: Customer,
    account: CustomerAccount,
) -> Response:
    if account is None:
        raise HTTPException(status_code=404, headers=_NO_STORE)
    return _customer_profile_page(
        request,
        options.saved,
        account=account,
        values=account,
        editing=options.edit == "1",
    )


@router.post(
    "",
    response_class=HTMLResponse,
    dependencies=[Depends(shopping_facade.load_header_counts)],
)
# UC-04 Main 3–5, E1, E2, AC-2 — Lưu các trường được sửa trên storefront.
async def save_customer_profile(
    request: Request,
    options: Annotated[schemas.AccountQuery, Query()],
    body: Annotated[schemas.ProfileForm, Form()],
    session_factory: SessionFactoryDep,
    actor: Customer,
    account: CustomerAccount,
) -> Response:
    fields, _ = body.submission()
    checkout = options.checkout == "1" and request.headers.get("accept") == "application/json"
    try:
        saved = await accounts.update_profile(session_factory, actor, fields, require_complete=checkout)
    except AccountFormError as error:
        if checkout:
            return JSONResponse(
                schemas.ProfileError(field=error.field, message=str(error)).model_dump(mode="json"),
                status_code=400,
                headers=_NO_STORE,
            )
        if account is None:
            raise HTTPException(status_code=404, headers=_NO_STORE)
        return _customer_profile_page(request, account=account, values=fields, editing=True, error=error)
    if checkout:
        return JSONResponse(
            schemas.CheckoutProfile(
                name=saved["name"],
                phone=saved["phone_number"],
                house_number=saved["house_number"],
                ward=saved["ward"],
                city=saved["city"],
            ).model_dump(mode="json"),
            headers=_NO_STORE,
        )
    return _redirect(request.url_for("customer_profile").path + "?saved=1")
