"""Hóa đơn trên portal Nhân viên: /portal/ordering/invoices/... (UC-27, chỉ đọc)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering.routers._portal import _NO_STORE, _reason_message
from app.modules.ordering.schemas import StaffInvoiceParams, StaffInvoicesPageQuery, StaffInvoicesQuery
from app.modules.ordering.services import invoices
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/ordering/invoices", tags=["ordering"])
_employee_auth = require_roles(Role.EMPLOYEE, login_route="portal_login")
Employee = Annotated[AuthenticatedSession, Depends(_employee_auth)]
_NOT_FOUND = ("Không tìm thấy hóa đơn", "Không tìm thấy hóa đơn.")
register_validation_page("staff_invoice_detail", *_NOT_FOUND)


# UC-27 Xem hóa đơn — danh sách main–sub của Nhân viên (specs/use-cases/ordering/UC-27-view-invoice.md)
@router.get("", response_class=HTMLResponse, name="staff_invoices")
async def staff_invoices(
    session_factory: SessionFactoryDep,
    request: Request,
    _actor: Employee,
    query: Annotated[StaffInvoicesPageQuery, Query()],
):
    htmx = request.headers.get("HX-Request") == "true"
    error = None
    try:
        invoice_query = StaffInvoicesQuery.model_validate(query.model_dump(exclude_none=True))
        page = await invoices.list_staff_invoices(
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
        page = invoices.empty_staff_invoices_page({
            "q": query.q or "",
            "payment": query.payment or "",
            "preset": query.preset or "all",
            "date_from": query.date_from or "",
            "date_to": query.date_to or "",
            "amount_preset": query.amount_preset or "all",
            "amount_from": query.amount_from or "",
            "amount_to": query.amount_to or "",
            "sort": query.sort or "issued_desc",
        })
    context = {**page, "error": error, "htmx": htmx, "active_nav": "invoices"}
    if htmx:
        return templates.TemplateResponse(
            request,
            "ordering/portal/invoices/_results.html",
            context,
            headers=_NO_STORE,
        )
    return templates.TemplateResponse(request, "ordering/portal/invoices/list.html", context, headers=_NO_STORE)


# Liên kết trực tiếp tới một hóa đơn: chuyển sang danh sách với ?selected={mã hóa đơn}
@router.get("/{invoice_id}", name="staff_invoice_detail")
async def staff_invoice_detail(
    session_factory: SessionFactoryDep,
    request: Request,
    _actor: Employee,
    params: Annotated[StaffInvoiceParams, Path()],
):
    invoice = await invoices.get_staff_invoice_by_id(
        session_factory, params.invoice_id,
    )
    if invoice is None:
        return await render_not_found_page(request, *_NOT_FOUND)
    target = request.url_for("staff_invoices").include_query_params(selected=params.invoice_id.upper())
    return RedirectResponse(target.path + "?" + target.query, status_code=303, headers=_NO_STORE)
