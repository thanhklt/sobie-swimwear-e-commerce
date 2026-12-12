"""Trang checkout storefront: /checkout, /checkout/cod, /checkout/qr (UC-19, UC-20)."""

from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config.settings import Config
from app.database.dependencies import SessionFactoryDep
from app.modules.ordering import errors
from app.modules.ordering.routers._storefront import (
    _NO_STORE,
    _PAGE_DEPENDENCIES,
    _login_redirect,
    _require_customer,
)
from app.modules.ordering.schemas import CheckoutPlaceForm, CheckoutQuery
from app.modules.ordering.services import checkout as checkout_service
from app.shared.web.rendering import templates

router = APIRouter(prefix="/checkout", tags=["ordering"])
_PLACE_ERRORS = (
    errors.EmptyCartError,
    errors.MissingShippingInfoError,
    errors.InsufficientStockError,
    errors.DiscountChangedError,
    LookupError,
    RuntimeError,
)


async def _checkout_page(
    session_factory,
    request: Request, account_key, *, voucher: str | None = None, shipping: dict | None = None,
    payment_method: str = "cod", error: str | None = None, status_code: int = 200,
):
    quote = await checkout_service.build_checkout_quote(
        session_factory, account_key, voucher_code=voucher
    )
    return templates.TemplateResponse(
        request,
        "ordering/storefront/checkout/page.html",
        {
            "title": "Thanh toán",
            "active_nav": "account",
            "quote": quote,
            "shipping": shipping or {},
            "payment_method": payment_method,
            "flash_error": error,
        },
        status_code=status_code,
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


# UC-19, UC-20: trang checkout (specs/use-cases/ordering/UC-19-place-order-cod.md)
@router.get("", response_class=HTMLResponse, name="checkout", dependencies=_PAGE_DEPENDENCIES)
async def checkout(session_factory: SessionFactoryDep, request: Request, query: Annotated[CheckoutQuery, Query()]):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    return await _checkout_page(session_factory, request, actor.account_key, voucher=query.voucher_value())


async def _place_checkout_order(session_factory, request: Request, form: CheckoutPlaceForm, *, payment_method: str):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    voucher = form.voucher_value()
    shipping = form.shipping()
    if payment_method == "qr" and not Config.QR_PAYMENT_ENABLED:
        return await _checkout_page(
            session_factory,
            request, actor.account_key, voucher=voucher, shipping=shipping,
            error="Hiện Sobie chỉ hỗ trợ thanh toán khi nhận hàng (COD).", status_code=409,
        )
    place_order = checkout_service.place_cod_order if payment_method == "cod" else checkout_service.place_qr_order
    try:
        order = await place_order(
            session_factory,
            account_key=actor.account_key,
            shipping=shipping,
            voucher_code=voucher,
            previous_quote=form.previous_quote(),
        )
    except _PLACE_ERRORS as exc:
        return await _checkout_page(
            session_factory,
            request, actor.account_key, voucher=voucher, shipping=shipping, payment_method=payment_method,
            error=str(exc), status_code=400 if isinstance(exc, errors.MissingShippingInfoError) else 409,
        )
    route_name = "order_placed" if payment_method == "cod" else "customer_order_detail"
    return RedirectResponse(
        request.url_for(route_name, order_code=order["order_code"]).path,
        status_code=303,
        headers=_NO_STORE,
    )


# UC-19 Đặt hàng COD
@router.post("/cod", name="checkout_cod", dependencies=_PAGE_DEPENDENCIES)
async def checkout_cod(
    session_factory: SessionFactoryDep,
    request: Request,
    form: Annotated[CheckoutPlaceForm, Form()],
):
    return await _place_checkout_order(session_factory, request, form, payment_method="cod")


# UC-20 Đặt hàng QR (đang tắt khi QR_PAYMENT_ENABLED = False)
@router.post("/qr", name="checkout_qr", dependencies=_PAGE_DEPENDENCIES)
async def checkout_qr(
    session_factory: SessionFactoryDep,
    request: Request,
    form: Annotated[CheckoutPlaceForm, Form()],
):
    return await _place_checkout_order(session_factory, request, form, payment_method="qr")
