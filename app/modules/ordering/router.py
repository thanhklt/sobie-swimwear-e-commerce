"""Tầng Route ordering: checkout + đơn hàng khách."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.error.exceptions import SessionAccessError
from app.modules.identity.facade import Role
from app.modules.ordering import invoice_service, service
from app.modules.ordering.schemas import ShippingInfo
from app.modules.ordering.service import (
    DiscountChangedError,
    EmptyCartError,
    InsufficientStockError,
    MissingShippingInfoError,
)
from app.shared.web.rendering import templates

router = APIRouter(prefix="/api/v1/ordering")
_NO_STORE = {"Cache-Control": "no-store"}
_PLACE_ERRORS = (
    EmptyCartError,
    MissingShippingInfoError,
    InsufficientStockError,
    DiscountChangedError,
    LookupError,
    RuntimeError,
)


def _require_customer(request: Request):
    actor = request.state.auth_session
    if actor is None:
        return None
    if actor.role != Role.CUSTOMER:
        raise SessionAccessError(status_code=403)
    return actor


def _login_redirect(request: Request, return_path: str) -> RedirectResponse:
    login = request.url_for("storefront_login").path
    query = urlencode({"return_url": return_path})
    return RedirectResponse(f"{login}?{query}", status_code=303, headers=_NO_STORE)


async def _voucher_from_request(request: Request) -> str | None:
    if request.method == "GET":
        raw = request.query_params.get("voucher") or request.query_params.get("voucher_code")
        return (raw or "").strip() or None
    form = await request.form()
    raw = form.get("voucher_code") or form.get("voucher")
    return str(raw).strip() if raw else None


async def _previous_quote_from_request(request: Request) -> dict | None:
    form = await request.form()
    subtotal = form.get("quoted_subtotal")
    discount = form.get("quoted_discount")
    source = form.get("quoted_source")
    if source not in ("NONE", "ORDER", "CODE") or not all(
        isinstance(value, str) and value.isascii() and value.isdecimal()
        for value in (subtotal, discount)
    ):
        return None
    try:
        return {"subtotal": int(subtotal), "selected_discount": int(discount), "selected_source": source}
    except ValueError:
        return None


async def _checkout_page(
    request: Request, account_key, *, voucher: str | None = None, shipping: dict | None = None,
    payment_method: str = "cod", error: str | None = None, status_code: int = 200,
):
    quote = await service.build_checkout_quote(
        request.app.state.shopping_session_factory, account_key, voucher_code=voucher
    )
    return templates.TemplateResponse(
        request,
        "ordering/checkout.html",
        {
            "title": "Thanh toán",
            "active_nav": "account",
            "quote": quote,
            "shipping": shipping or {},
            "payment_method": payment_method,
            "flash_error": error,
            "cart_count": quote["item_count"],
        },
        status_code=status_code,
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


@router.get("/checkout", response_class=HTMLResponse, name="checkout")
async def checkout(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    return await _checkout_page(request, actor.account_key, voucher=await _voucher_from_request(request))


@router.post("/discount-preview", name="ordering_discount_preview")
async def discount_preview(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return JSONResponse({"message": "Cần đăng nhập."}, status_code=401, headers=_NO_STORE)
    voucher = await _voucher_from_request(request)
    quote = await service.preview_cart_discount(
        request.app.state.shopping_session_factory, actor.account_key, voucher_code=voucher
    )
    return JSONResponse(
        {
            "subtotal": quote["subtotal"],
            "shipping_fee": quote["shipping_fee"],
            "discount_amount": quote["discount_amount"],
            "selected_source": quote["selected_source"],
            "discount_label": quote["discount_label"],
            "discount_notice": quote["discount_notice"],
            "total_price": quote["total_price"],
            "voucher_code": quote["voucher_code"],
            "cart_count": quote["item_count"],
            "items": quote["lines"],
        },
        headers=_NO_STORE,
    )


async def _place_checkout_order(request: Request, *, payment_method: str):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    voucher = await _voucher_from_request(request)
    form = await request.form()
    shipping = {
        field: form[field] if field in form and isinstance(form[field], str) else ""
        for field in ShippingInfo.model_fields
    }
    place_order = service.place_cod_order if payment_method == "cod" else service.place_qr_order
    try:
        order = await place_order(
            request.app.state.shopping_session_factory,
            account_key=actor.account_key,
            shipping=shipping,
            voucher_code=voucher,
            previous_quote=await _previous_quote_from_request(request),
        )
    except _PLACE_ERRORS as exc:
        return await _checkout_page(
            request, actor.account_key, voucher=voucher, shipping=shipping, payment_method=payment_method,
            error=str(exc), status_code=400 if isinstance(exc, MissingShippingInfoError) else 409,
        )
    return RedirectResponse(
        request.url_for("customer_order_detail", order_code=order["order_code"]).path,
        status_code=303,
        headers=_NO_STORE,
    )


@router.post("/checkout/cod", name="checkout_cod")
async def checkout_cod(request: Request):
    return await _place_checkout_order(request, payment_method="cod")


@router.post("/checkout/qr", name="checkout_qr")
async def checkout_qr(request: Request):
    return await _place_checkout_order(request, payment_method="qr")


@router.get("/orders", response_class=HTMLResponse, name="customer_orders")
async def customer_orders(request: Request, status: str | None = None):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("customer_orders").path)
    status_filter = status if status in service.LIST_TAB_LABELS else None
    data = await service.list_customer_orders(
        request.app.state.shopping_session_factory,
        actor.account_key,
        status=status_filter,
    )
    return templates.TemplateResponse(
        request,
        "ordering/orders.html",
        {
            "title": "Đơn hàng của tôi",
            "active_nav": "account",
            "orders": data["orders"],
            "counts": data["counts"],
            "total_count": data["total_count"],
            "status_filter": status_filter or "all",
            "status_labels": service.LIST_TAB_LABELS,
            "profile_url": request.url_for("customer_profile").path,
            "cart_count": await _cart_count(request, actor.account_key),
        },
        headers=_NO_STORE,
    )


@router.get("/orders/{order_code}", response_class=HTMLResponse, name="customer_order_detail")
async def customer_order_detail(request: Request, order_code: str):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(
            request, request.url_for("customer_order_detail", order_code=order_code).path
        )
    order = await service.get_customer_order(
        request.app.state.shopping_session_factory, actor.account_key, order_code
    )
    if order is None:
        return templates.TemplateResponse(
            request,
            "ordering/orders.html",
            {
                "title": "Đơn hàng của tôi",
                "active_nav": "account",
                "orders": [],
                "counts": {},
                "total_count": 0,
                "status_filter": "all",
                "status_labels": service.LIST_TAB_LABELS,
                "profile_url": request.url_for("customer_profile").path,
                "flash_error": "Không tìm thấy đơn hàng.",
                "cart_count": await _cart_count(request, actor.account_key),
            },
            status_code=404,
            headers=_NO_STORE,
        )
    invoice_id = None
    if order["order_status"] == "DELIVERED":
        invoice_id = await invoice_service.customer_invoice_id_for_order(
            request.app.state.shopping_session_factory, actor.account_key, order["order_code"]
        )
    return templates.TemplateResponse(
        request,
        "ordering/order_detail.html",
        {
            "title": f"Đơn #{order['order_code']}",
            "active_nav": "account",
            "order": order,
            "invoice_id": invoice_id,
            "cancel_success": order["cancelled"] and request.query_params.get("cancelled") == "1",
            "cancel_error": request.query_params.get("cancel_error", "")[:500],
            "orders_url": request.url_for("customer_orders").path,
            "profile_url": request.url_for("customer_profile").path,
            "cart_count": await _cart_count(request, actor.account_key),
        },
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


async def _cart_count(request: Request, account_key):
    from app.modules.shopping.service import get_cart_count

    return await get_cart_count(request.app.state.shopping_session_factory, account_key)
