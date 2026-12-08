"""Tầng Route ordering: checkout + đơn hàng khách."""

from __future__ import annotations

import re
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.datastructures import FormData

from app.config.settings import Config
from app.error.exceptions import SessionAccessError
from app.error.handlers import register_validation_page
from app.modules.identity import facade as identity_facade
from app.modules.ordering import invoice_service, service
from app.modules.ordering.cancellation_service import CUSTOMER_CANCELLATION_MESSAGES
from app.modules.ordering.schemas import CustomerOrdersQuery, OrderCodeParams, ShippingInfo
from app.modules.ordering.service import (
    DiscountChangedError,
    EmptyCartError,
    InsufficientStockError,
    MissingShippingInfoError,
)
from app.modules.shopping import facade as shopping_facade
from app.shared.web.rendering import templates

router = APIRouter(prefix="/api/v1/ordering", tags=["ordering"])
_NO_STORE = {"Cache-Control": "no-store"}
_ORDER_NOT_FOUND = "Không tìm thấy đơn hàng."
register_validation_page("order_placed", "Không tìm thấy đơn hàng", _ORDER_NOT_FOUND)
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
    if actor.role != identity_facade.Role.CUSTOMER:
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


def _guest_quantities_from_form(form: FormData) -> dict[UUID, int]:
    variants, quantities = form.getlist("variant_key"), form.getlist("quantity")
    if len(variants) != len(quantities) or len(variants) > 100:
        raise ValueError
    items = []
    for variant, quantity in zip(variants, quantities):
        if not isinstance(quantity, str) or not re.fullmatch(r"[0-9]{1,10}", quantity):
            raise ValueError
        count = int(quantity)
        if not 0 < count <= 2_147_483_647:
            raise ValueError
        items.append((UUID(str(variant)), count))
    return shopping_facade.normalize_guest_quantities(items)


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
        return {
            "subtotal": int(subtotal), "selected_discount": int(discount), "selected_source": source,
            "quote_token": form.get("quote_token"),
        }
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
        },
        status_code=status_code,
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


@router.get(
    "/checkout", response_class=HTMLResponse, name="checkout",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def checkout(request: Request):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("checkout").path)
    return await _checkout_page(request, actor.account_key, voucher=await _voucher_from_request(request))


@router.post("/discount-preview", name="ordering_discount_preview")
async def discount_preview(request: Request):
    actor = _require_customer(request)
    guest_quantities = None
    if actor is None:
        try:
            media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
            if media_type != "application/x-www-form-urlencoded":
                raise ValueError
            guest_quantities = _guest_quantities_from_form(await request.form())
        except ValueError:
            return JSONResponse(
                {"message": "Dữ liệu giỏ hàng không hợp lệ."}, status_code=400, headers=_NO_STORE,
            )
    voucher = await _voucher_from_request(request)
    quote = await service.preview_cart_discount(
        request.app.state.shopping_session_factory, actor.account_key if actor else None,
        voucher_code=voucher, guest_quantities=guest_quantities,
    )
    return JSONResponse(
        {
            "subtotal": quote["subtotal"],
            "quote_token": quote["quote_token"],
            "original_subtotal": quote["original_subtotal"],
            "product_discount": quote["product_discount"],
            "has_blocked_lines": quote["has_blocked_lines"],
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
    if payment_method == "qr" and not Config.QR_PAYMENT_ENABLED:
        return await _checkout_page(
            request, actor.account_key, voucher=voucher, shipping=shipping,
            error="Hiện Sobie chỉ hỗ trợ thanh toán khi nhận hàng (COD).", status_code=409,
        )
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
    route_name = "order_placed" if payment_method == "cod" else "customer_order_detail"
    return RedirectResponse(
        request.url_for(route_name, order_code=order["order_code"]).path,
        status_code=303,
        headers=_NO_STORE,
    )


@router.post("/checkout/cod", name="checkout_cod", dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
async def checkout_cod(request: Request):
    return await _place_checkout_order(request, payment_method="cod")


@router.post("/checkout/qr", name="checkout_qr", dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
async def checkout_qr(request: Request):
    return await _place_checkout_order(request, payment_method="qr")


@router.get(
    "/orders", response_class=HTMLResponse, name="customer_orders",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def customer_orders(request: Request, query: Annotated[CustomerOrdersQuery, Query()]):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("customer_orders").path)
    status_filter = query.status if query.status in service.LIST_TAB_LABELS else None
    return await _customer_orders_page(
        request, actor.account_key, status_filter=status_filter, page=query.page, q=query.q, days=query.days,
    )


async def _customer_orders_page(
    request: Request, account_key, *, status_filter=None, page=1, q="", days=None, not_found=False,
):
    data = await service.list_customer_orders(
        request.app.state.shopping_session_factory, account_key, status=status_filter, page=page, q=q, days=days,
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
            "q": q,
            "days": days,
            "order_filters": [(key, value) for key, value in (("q", q), ("days", days)) if value],
            "page": data["page"],
            "pages": data["pages"],
            "status_labels": service.LIST_TAB_LABELS,
            "profile_url": request.url_for("customer_profile").path,
            "flash_error": _ORDER_NOT_FOUND if not_found else None,
        },
        status_code=404 if not_found else 200,
        headers=_NO_STORE,
    )


@router.get(
    "/orders/{order_code}/placed", response_class=HTMLResponse, name="order_placed",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def order_placed(request: Request, params: Annotated[OrderCodeParams, Path()]):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url.path)
    order = await service.get_customer_order(
        request.app.state.shopping_session_factory, actor.account_key, params.order_code
    )
    if order is None:
        return await _customer_orders_page(request, actor.account_key, not_found=True)
    if order["order_status"] != "PENDING":
        return RedirectResponse(
            request.url_for("customer_order_detail", order_code=order["order_code"]).path,
            status_code=303,
            headers=_NO_STORE,
        )
    return templates.TemplateResponse(
        request,
        "ordering/order_placed.html",
        {"active_nav": "account", "order": order},
        headers=_NO_STORE,
    )


@router.get(
    "/orders/{order_code}", response_class=HTMLResponse, name="customer_order_detail",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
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
        return await _customer_orders_page(request, actor.account_key, not_found=True)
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
            "cancel_error": CUSTOMER_CANCELLATION_MESSAGES.get(request.query_params.get("cancel_error")),
            "orders_url": request.url_for("customer_orders").path,
        },
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )
