"""Đơn hàng của khách: /account/orders/... (UC-21 theo dõi, UC-22 khách hủy, UC-27 hóa đơn của khách)."""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import errors
from app.modules.ordering.routers._storefront import (
    _NO_STORE,
    _PAGE_DEPENDENCIES,
    _login_redirect,
    _require_customer,
)
from app.modules.ordering.schemas import (
    CustomerOrderDetailParams,
    CustomerOrderDetailQuery,
    CustomerOrdersQuery,
    OrderCodeParams,
)
from app.modules.ordering.services import cancellation, invoices
from app.modules.ordering.services import customer_orders as customer_orders_service
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/account/orders", tags=["ordering"])
_customer_auth = require_roles(Role.CUSTOMER, login_route="storefront_login")
Customer = Annotated[AuthenticatedSession, Depends(_customer_auth)]
_ACTION_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_ORDER_NOT_FOUND = "Không tìm thấy đơn hàng."
_ORDER_NOT_FOUND_PAGE = ("Không tìm thấy đơn hàng", _ORDER_NOT_FOUND)
_INVOICE_NOT_FOUND_PAGE = ("Không tìm thấy hóa đơn", "Không tìm thấy hóa đơn.")
register_validation_page("order_placed", *_ORDER_NOT_FOUND_PAGE)
register_validation_page("customer_cancel_order", *_ORDER_NOT_FOUND_PAGE)
register_validation_page("customer_order_invoice", *_INVOICE_NOT_FOUND_PAGE)


async def _customer_orders_page(
    session_factory,
    request: Request, account_key, *, status_filter=None, page=1, q="", days=None, not_found=False,
):
    data = await customer_orders_service.list_customer_orders(
        session_factory, account_key, status=status_filter, page=page, q=q, days=days,
    )
    return templates.TemplateResponse(
        request,
        "ordering/storefront/orders/list.html",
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
            "status_labels": customer_orders_service.LIST_TAB_LABELS,
            "profile_url": request.url_for("customer_profile").path,
            "flash_error": _ORDER_NOT_FOUND if not_found else None,
        },
        status_code=404 if not_found else 200,
        headers=_NO_STORE,
    )


# UC-21 Theo dõi đơn hàng — danh sách (specs/use-cases/ordering/UC-21-track-order.md)
@router.get("", response_class=HTMLResponse, name="customer_orders", dependencies=_PAGE_DEPENDENCIES)
async def customer_orders(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[CustomerOrdersQuery, Query()],
):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url_for("customer_orders").path)
    status_filter = query.status if query.status in customer_orders_service.LIST_TAB_LABELS else None
    return await _customer_orders_page(
        session_factory,
        request, actor.account_key, status_filter=status_filter, page=query.page, q=query.q, days=query.days,
    )


# UC-19 Main 7: trang đặt hàng thành công
@router.get(
    "/{order_code}/placed", response_class=HTMLResponse, name="order_placed", dependencies=_PAGE_DEPENDENCIES,
)
async def order_placed(
    session_factory: SessionFactoryDep,
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(request, request.url.path)
    order = await customer_orders_service.get_customer_order(
        session_factory, actor.account_key, params.order_code
    )
    if order is None:
        return await _customer_orders_page(session_factory, request, actor.account_key, not_found=True)
    if order["order_status"] != "PENDING":
        return RedirectResponse(
            request.url_for("customer_order_detail", order_code=order["order_code"]).path,
            status_code=303,
            headers=_NO_STORE,
        )
    return templates.TemplateResponse(
        request,
        "ordering/storefront/orders/placed.html",
        {"active_nav": "account", "order": order},
        headers=_NO_STORE,
    )


# UC-21 Theo dõi đơn hàng — chi tiết
@router.get(
    "/{order_code}", response_class=HTMLResponse, name="customer_order_detail", dependencies=_PAGE_DEPENDENCIES,
)
async def customer_order_detail(
    session_factory: SessionFactoryDep,
    request: Request,
    params: Annotated[CustomerOrderDetailParams, Path()],
    query: Annotated[CustomerOrderDetailQuery, Query()],
):
    actor = _require_customer(request)
    if actor is None:
        return _login_redirect(
            request, request.url_for("customer_order_detail", order_code=params.order_code).path
        )
    order = await customer_orders_service.get_customer_order(
        session_factory, actor.account_key, params.order_code
    )
    if order is None:
        return await _customer_orders_page(session_factory, request, actor.account_key, not_found=True)
    invoice_id = None
    if order["order_status"] == "DELIVERED":
        invoice_id = await invoices.customer_invoice_id_for_order(
            session_factory, actor.account_key, order["order_code"]
        )
    return templates.TemplateResponse(
        request,
        "ordering/storefront/orders/detail.html",
        {
            "title": f"Đơn #{order['order_code']}",
            "active_nav": "account",
            "order": order,
            "invoice_id": invoice_id,
            "cancel_success": order["cancelled"] and query.cancelled == "1",
            "cancel_error": errors.CUSTOMER_CANCELLATION_MESSAGES.get(query.cancel_error),
            "orders_url": request.url_for("customer_orders").path,
        },
        headers=_NO_STORE | {"Referrer-Policy": "strict-origin"},
    )


# UC-22 Hủy đơn hàng — khách hủy (specs/use-cases/ordering/UC-22-cancel-order.md)
@router.post("/{order_code}/cancel", response_class=HTMLResponse, name="customer_cancel_order")
async def customer_cancel_order(
    session_factory: SessionFactoryDep,
    request: Request, params: Annotated[OrderCodeParams, Path()], actor: Customer,
):
    try:
        await cancellation.cancel_order(session_factory, params.order_code, actor=actor)
    except errors.OrderNotFound:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND_PAGE)
    except errors.CancellationError as exc:
        return _order_redirect(request, params.order_code, {"cancel_error": exc.code})
    return _order_redirect(request, params.order_code, {"cancelled": "1"})


def _order_redirect(request: Request, code: str, params: dict[str, str]):
    path = request.url_for("customer_order_detail", order_code=code).path
    return RedirectResponse(f"{path}?{urlencode(params)}", status_code=303, headers=_ACTION_NO_STORE)


# UC-27 Xem hóa đơn — khách (specs/use-cases/ordering/UC-27-view-invoice.md)
@router.get(
    "/{order_code}/invoice", response_class=HTMLResponse, name="customer_order_invoice",
    dependencies=_PAGE_DEPENDENCIES,
)
async def customer_order_invoice(
    session_factory: SessionFactoryDep,
    request: Request,
    actor: Customer,
    params: Annotated[OrderCodeParams, Path()],
):
    try:
        invoice = await invoices.get_customer_invoice(session_factory, actor.account_key, params.order_code)
    except errors.InvoiceUnavailableError:
        return await render_not_found_page(request, "Đơn chưa có hóa đơn", "Đơn chưa có hóa đơn.")
    if invoice is None:
        return await render_not_found_page(request, *_INVOICE_NOT_FOUND_PAGE)
    return templates.TemplateResponse(
        request,
        "ordering/storefront/orders/invoice.html",
        {
            "invoice": invoice,
            "active_nav": "account",
        },
        headers=_ACTION_NO_STORE,
    )
