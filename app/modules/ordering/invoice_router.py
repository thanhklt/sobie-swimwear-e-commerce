"""Các trang xem hóa đơn chỉ đọc (UC-27)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import invoice_service
from app.modules.ordering.schemas import (
    OrderCodeParams, StaffInvoiceListQuery, StaffInvoiceParams,
)
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(tags=["ordering"])
Customer = Annotated[AuthenticatedSession, Depends(require_roles(Role.CUSTOMER, login_route="storefront_login"))]
Employee = Annotated[AuthenticatedSession, Depends(require_roles(Role.EMPLOYEE, login_route="portal_login"))]
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_NOT_FOUND = ("Không tìm thấy hóa đơn", "Không tìm thấy hóa đơn.")
register_validation_page("customer_order_invoice", *_NOT_FOUND)
register_validation_page("staff_invoice_detail", *_NOT_FOUND)


@router.get(
    "/api/v1/ordering/orders/{order_code}/invoice", response_class=HTMLResponse, name="customer_order_invoice",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def customer_order_invoice(request: Request, actor: Customer, params: Annotated[OrderCodeParams, Path()]):
    session_factory = request.app.state.shopping_session_factory
    try:
        invoice = await invoice_service.get_customer_invoice(session_factory, actor.account_key, params.order_code)
    except invoice_service.InvoiceUnavailableError:
        return await render_not_found_page(request, "Đơn chưa có hóa đơn", "Đơn chưa có hóa đơn.")
    if invoice is None:
        return await render_not_found_page(request, *_NOT_FOUND)
    return templates.TemplateResponse(
        request,
        "ordering/customer_invoice.html",
        {
            "invoice": invoice,
            "active_nav": "account",
        },
        headers=_NO_STORE,
    )


@router.get("/admin/invoices", response_class=HTMLResponse, name="staff_invoices")
async def staff_invoices(request: Request, _actor: Employee, query: Annotated[StaffInvoiceListQuery, Query()]):
    data = await invoice_service.list_staff_invoices(
        request.app.state.shopping_session_factory, q=query.q, page=query.page,
    )
    return templates.TemplateResponse(request, "ordering/staff_invoices.html", data, headers=_NO_STORE)


@router.get("/admin/invoices/{invoice_id}", response_class=HTMLResponse, name="staff_invoice_detail")
async def staff_invoice_detail(request: Request, _actor: Employee, params: Annotated[StaffInvoiceParams, Path()]):
    invoice = await invoice_service.get_staff_invoice(
        request.app.state.shopping_session_factory, params.invoice_id,
    )
    if invoice is None:
        return await render_not_found_page(request, *_NOT_FOUND)
    return templates.TemplateResponse(
        request, "ordering/staff_invoice.html", {"invoice": invoice}, headers=_NO_STORE,
    )
