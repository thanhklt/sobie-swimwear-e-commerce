"""Các trang xem hóa đơn chỉ đọc (UC-27)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import ValidationError

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.identity import facade as identity_facade
from app.modules.ordering import invoice_pdf, invoice_service, staff_portal_service as portal
from app.modules.ordering.schemas import (
    OrderCodeParams,
    StaffInvoiceParams,
    StaffInvoicesQuery,
)
from app.modules.shopping import facade as shopping_facade
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(tags=["ordering"])
_customer_auth = require_roles(Role.CUSTOMER, login_route="storefront_login")
_employee_auth = require_roles(Role.EMPLOYEE, login_route="portal_login")
Customer = Annotated[AuthenticatedSession, Depends(_customer_auth)]
Employee = Annotated[AuthenticatedSession, Depends(_employee_auth)]
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_NOT_FOUND = ("Không tìm thấy hóa đơn", "Không tìm thấy hóa đơn.")
register_validation_page("customer_order_invoice", *_NOT_FOUND)
register_validation_page("staff_invoice_detail", *_NOT_FOUND)
register_validation_page("employee_order_invoice", *_NOT_FOUND)
register_validation_page("employee_invoice_pdf", *_NOT_FOUND)


def _reason_message(exc: ValidationError) -> str:
    message = exc.errors()[0].get("msg") or "Tham số không hợp lệ."
    prefix = "Value error, "
    return message[len(prefix):] if message.startswith(prefix) else message


@router.get(
    "/api/v1/ordering/orders/{order_code}/invoice", response_class=HTMLResponse, name="customer_order_invoice",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def customer_order_invoice(request: Request, actor: Customer, params: Annotated[OrderCodeParams, Path()]):
    session_factory = request.app.state.shopping_session_factory
    try:
        invoice = await invoice_service.get_customer_invoice(session_factory, actor.account_key, params.order_code)
    except invoice_service.InvoiceUnavailableError:
        return render_not_found_page(request, "Đơn chưa có hóa đơn", "Đơn chưa có hóa đơn.")
    if invoice is None:
        return render_not_found_page(request, *_NOT_FOUND)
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
async def staff_invoices(request: Request, _actor: Employee):
    htmx = request.headers.get("HX-Request") == "true"
    session_factory = request.app.state.shopping_session_factory
    error = None
    try:
        invoice_query = StaffInvoicesQuery.model_validate(dict(request.query_params))
        page = await portal.list_staff_invoices(
            session_factory,
            q=invoice_query.q,
            page=invoice_query.page,
            payment=invoice_query.payment,
            preset=invoice_query.preset,
            date_from=invoice_query.date_from,
            date_to=invoice_query.date_to,
            amount_preset=invoice_query.amount_preset,
            amount_from=invoice_query.amount_from,
            amount_to=invoice_query.amount_to,
            sort=invoice_query.sort,
            selected=invoice_query.selected,
        )
    except (ValidationError, ValueError) as exc:
        error = _reason_message(exc) if isinstance(exc, ValidationError) else str(exc)
        page = await portal.list_staff_invoices(session_factory, preset="all", page=1)
        page["filters"] = {
            "q": request.query_params.get("q") or "",
            "payment": request.query_params.get("payment") or "",
            "preset": request.query_params.get("preset") or "all",
            "date_from": request.query_params.get("date_from") or "",
            "date_to": request.query_params.get("date_to") or "",
            "amount_preset": request.query_params.get("amount_preset") or "all",
            "amount_from": request.query_params.get("amount_from") or "",
            "amount_to": request.query_params.get("amount_to") or "",
            "sort": request.query_params.get("sort") or "issued_desc",
        }
        page["invoices"] = []
        page["total"] = 0
        page["selected"] = ""
        page["selected_invoice"] = None
        page["pager_items"] = []
        page["prev_query"] = None
        page["next_query"] = None
    context = {**page, "error": error, "htmx": htmx, "active_nav": "invoices"}
    if htmx:
        return templates.TemplateResponse(
            request,
            "ordering/staff/_invoices_results.html",
            context,
            headers=_NO_STORE,
        )
    return templates.TemplateResponse(request, "ordering/staff/invoices.html", context, headers=_NO_STORE)


@router.get("/admin/invoices/{invoice_id}", response_class=HTMLResponse, name="staff_invoice_detail")
async def staff_invoice_detail(request: Request, _actor: Employee, params: Annotated[StaffInvoiceParams, Path()]):
    order_code = portal.order_code_from_invoice_id(params.invoice_id)
    try:
        invoice = await portal.get_staff_invoice(request.app.state.shopping_session_factory, order_code)
    except LookupError as exc:
        return render_not_found_page(request, str(exc), str(exc))
    return templates.TemplateResponse(
        request,
        "ordering/staff/invoice.html",
        {"invoice": invoice, "invoice_from": "invoices", "active_nav": "invoices"},
        headers=_NO_STORE,
    )


@router.get(
    "/admin/orders/{order_code}/invoice", response_class=HTMLResponse, name="employee_order_invoice",
)
async def employee_order_invoice(
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    _actor: Employee,
    from_: Annotated[str | None, Query(alias="from")] = None,
):
    try:
        invoice = await portal.get_staff_invoice(request.app.state.shopping_session_factory, params.order_code)
    except LookupError as exc:
        return render_not_found_page(request, str(exc), str(exc))
    source = (from_ or "").strip().lower()
    if source not in {"invoices", "order"}:
        source = "order"
    return templates.TemplateResponse(
        request,
        "ordering/staff/invoice.html",
        {"invoice": invoice, "invoice_from": source, "active_nav": "invoices" if source == "invoices" else "orders"},
        headers=_NO_STORE,
    )


@router.get("/admin/orders/{order_code}/invoice.pdf", name="employee_invoice_pdf")
async def employee_invoice_pdf(
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    _actor: Employee,
):
    try:
        invoice = await portal.get_staff_invoice(request.app.state.shopping_session_factory, params.order_code)
    except LookupError:
        return HTMLResponse(_NOT_FOUND[1], status_code=404, headers=_NO_STORE)
    try:
        payload = invoice_pdf.build_invoice_pdf(invoice)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return HTMLResponse("Không xuất được PDF hóa đơn.", status_code=500, headers=_NO_STORE)
    filename = f"{invoice['invoice_id']}.pdf"
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={
            **_NO_STORE,
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )