"""Tầng Route ordering: checkout + đơn hàng khách."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.error.exceptions import SessionAccessError
from app.modules.identity.facade import Role, customer_account_sidebar
from app.modules.ordering import service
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


def _checkout_error_redirect(request: Request, message: str, *, voucher: str | None = None):
    query = {"error": message}
    if voucher:
        query["voucher"] = voucher
    return RedirectResponse(
        request.url_for("checkout").path + "?" + urlencode(query),
        status_code=303,
        headers=_NO_STORE,
    )


@router.get("/checkout", response_class=HTMLResponse, name="checkout")
async def checkout(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    voucher = await _voucher_from_request(request)
    quote = await service.build_checkout_quote(
        request.app.state.shopping_session_factory, actor.account_key, voucher_code=voucher
    )
    return templates.TemplateResponse(
        request,
        "ordering/checkout.html",
        {
            "title": "Thanh toán",
            "active_nav": "account",
            "quote": quote,
            "flash_error": request.query_params.get("error"),
            "cart_count": quote["item_count"],
        },
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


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
            "discount_label": quote["discount_label"],
            "discount_notice": quote["discount_notice"],
            "total_price": quote["total_price"],
            "voucher_code": quote["voucher_code"],
            "cart_count": quote["item_count"],
            "items": quote["lines"],
        },
        headers=_NO_STORE,
    )


@router.post("/checkout/cod", name="checkout_cod")
async def checkout_cod(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    voucher = await _voucher_from_request(request)
    quote = await service.build_checkout_quote(
        request.app.state.shopping_session_factory, actor.account_key, voucher_code=voucher
    )
    shipping = quote["profile"] or {}
    try:
        order = await service.place_cod_order(
            request.app.state.shopping_session_factory,
            account_key=actor.account_key,
            shipping=shipping,
            voucher_code=voucher,
            previous_quote=await _previous_quote_from_request(request),
        )
    except _PLACE_ERRORS as exc:
        return _checkout_error_redirect(request, str(exc), voucher=voucher)
    return RedirectResponse(
        request.url_for("customer_order_detail", order_code=order["order_code"]).path,
        status_code=303,
        headers=_NO_STORE,
    )


@router.post("/checkout/qr", name="checkout_qr")
async def checkout_qr(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    voucher = await _voucher_from_request(request)
    quote = await service.build_checkout_quote(
        request.app.state.shopping_session_factory, actor.account_key, voucher_code=voucher
    )
    shipping = quote["profile"] or {}
    try:
        order = await service.place_qr_order(
            request.app.state.shopping_session_factory,
            account_key=actor.account_key,
            shipping=shipping,
            voucher_code=voucher,
            previous_quote=await _previous_quote_from_request(request),
        )
    except _PLACE_ERRORS as exc:
        return _checkout_error_redirect(request, str(exc), voucher=voucher)
    return RedirectResponse(
        request.url_for("customer_order_detail", order_code=order["order_code"]).path,
        status_code=303,
        headers=_NO_STORE,
    )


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
    account = await customer_account_sidebar(request, actor.account_key)
    return templates.TemplateResponse(
        request,
        "ordering/orders.html",
        {
            "title": "Đơn hàng của tôi",
            "active_nav": "account",
            "account": account,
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
    account = await customer_account_sidebar(request, actor.account_key)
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
                "account": account,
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
    return templates.TemplateResponse(
        request,
        "ordering/order_detail.html",
        {
            "title": f"Đơn #{order['order_code']}",
            "active_nav": "account",
            "account": account,
            "order": order,
            "orders_url": request.url_for("customer_orders").path,
            "profile_url": request.url_for("customer_profile").path,
            "cart_count": await _cart_count(request, actor.account_key),
        },
        headers=_NO_STORE,
    )


async def _cart_count(request: Request, account_key):
    from app.modules.shopping.service import get_cart_count

    return await get_cart_count(request.app.state.shopping_session_factory, account_key)
