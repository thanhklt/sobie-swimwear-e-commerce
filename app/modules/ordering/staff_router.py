"""Trang HTML quản lý đơn hàng của Nhân viên."""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError

from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import invoice_pdf, schemas, service
from app.modules.ordering.service import CancelReasonError
from app.security.origin import has_allowed_origin
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/api/v1/ordering/staff", tags=["ordering"])
employee_only = require_roles(Role.EMPLOYEE, login_route="portal_login")
Employee = Annotated[AuthenticatedSession, Depends(employee_only)]
_NO_STORE = {
    "Cache-Control": "no-store",
    "Vary": "HX-Request",
    "Referrer-Policy": "strict-origin",
}


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)


def _render(request: Request, page: str, context: dict, status: int = 200, *, active_nav: str = "orders"):
    return templates.TemplateResponse(
        request,
        f"ordering/staff/{page}.html",
        {"active_nav": active_nav, **context},
        status_code=status,
        headers=_NO_STORE,
    )


def _detail_redirect(request: Request, code: str, *, notice: str | None = None, error: str | None = None, error_field: str | None = None):
    params = {}
    if notice:
        params["notice"] = notice
    if error:
        params["error"] = error
    if error_field:
        params["field"] = error_field
    url = request.url_for("staff_order_detail", code=code).path
    if params:
        url = f"{url}?{urlencode(params)}"
    return RedirectResponse(url, status_code=303, headers=_NO_STORE)


def _reason_message(exc: ValidationError) -> str:
    message = exc.errors()[0].get("msg") or "Lý do hủy không hợp lệ."
    prefix = "Value error, "
    return message[len(prefix):] if message.startswith(prefix) else message


# UC-23 Xác nhận đơn hàng — Main 1–5; 2a; tìm kiếm HTMX partial giữ focus (specs/use-cases/ordering/UC-23-confirm-order.md)
# UC-27 Xem hóa đơn — 1a; AC-3 (specs/use-cases/ordering/UC-27-view-invoice.md)
@router.get("/orders", response_class=HTMLResponse, name="staff_orders")
async def staff_orders(
    request: Request,
    _employee: Employee,
    db=Depends(_db),
    view: str | None = None,
):
    htmx = request.headers.get("HX-Request") == "true"
    if (view or "").strip().lower() == "invoices":
        error = None
        try:
            invoice_query = schemas.StaffInvoicesQuery.model_validate(
                {key: value for key, value in request.query_params.multi_items() if key != "view"}
            )
            page = await service.list_staff_invoices(
                db,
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
            page = await service.list_staff_invoices(db, preset="all", page=1)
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
        context = {**page, "error": error, "htmx": htmx, "list_tab": "invoices"}
        if htmx:
            return templates.TemplateResponse(
                request,
                "ordering/staff/_invoices_results.html",
                {"active_nav": "invoices", **context},
                headers=_NO_STORE,
            )
        return _render(request, "invoices", context, active_nav="invoices")

    error = None
    try:
        order_query = schemas.StaffOrdersQuery.model_validate(
            {
                key: value
                for key, value in request.query_params.multi_items()
                # UC-23 v14: trang đơn không nhận payment_status trên query.
                if key not in {"view", "payment", "payment_status"}
            }
        )
        page = await service.list_staff_orders(
            db, status=order_query.status, preset=order_query.preset,
            date_from=order_query.date_from, date_to=order_query.date_to,
            q=order_query.q, page=order_query.page,
            amount_preset=order_query.amount_preset,
            amount_from=order_query.amount_from, amount_to=order_query.amount_to,
            payment_method=order_query.payment_method,
        )
    except (ValidationError, ValueError) as exc:
        error = _reason_message(exc) if isinstance(exc, ValidationError) else str(exc)
        page = await service.list_staff_orders(db, preset="all", page=1)
        page["filters"] = {
            "status": request.query_params.get("status") or "",
            "payment_method": request.query_params.get("payment_method") or "",
            "preset": request.query_params.get("preset") or "all",
            "date_from": request.query_params.get("date_from") or "",
            "date_to": request.query_params.get("date_to") or "",
            "q": request.query_params.get("q") or "",
            "amount_preset": request.query_params.get("amount_preset") or "all",
            "amount_from": request.query_params.get("amount_from") or "",
            "amount_to": request.query_params.get("amount_to") or "",
        }
        page["orders"] = []
        page["total"] = 0
        page["range_from"] = 0
        page["range_to"] = 0
        page["pager_items"] = []
        page["prev_query"] = None
        page["next_query"] = None
    context = {**page, "error": error, "htmx": htmx, "list_tab": "orders"}
    if htmx:
        return templates.TemplateResponse(
            request,
            "ordering/staff/_orders_results.html",
            {"active_nav": "orders", **context},
            headers=_NO_STORE,
        )
    return _render(request, "orders", context)


def _wants_order_detail_modal(request: Request) -> bool:
    modal = (request.query_params.get("modal") or "").strip().lower()
    return modal in {"1", "true", "yes"}


# UC-23 Xác nhận đơn hàng — Main 6; UC-22 Main 1; UC-27 E2; UC-40 Main 2 (specs/use-cases/ordering/UC-23-confirm-order.md)
@router.get("/orders/{code}", response_class=HTMLResponse, name="staff_order_detail")
async def staff_order_detail(
    request: Request,
    params: Annotated[schemas.OrderCodePath, Path()],
    _employee: Employee,
    db=Depends(_db),
):
    wants_modal = _wants_order_detail_modal(request)
    order = await service.get_staff_order(db, params.code)
    if order is None:
        if wants_modal:
            return templates.TemplateResponse(
                request,
                "ordering/staff/_order_detail_modal.html",
                {"active_nav": "orders", "order": None, "error": "Không tìm thấy đơn hàng."},
                status_code=404,
                headers=_NO_STORE,
            )
        return _render(request, "missing", {"message": "Không tìm thấy đơn hàng."}, 404)
    if wants_modal:
        return templates.TemplateResponse(
            request,
            "ordering/staff/_order_detail_modal.html",
            {
                "active_nav": "orders",
                "order": order,
                "error": None,
                "notice": request.query_params.get("notice"),
            },
            headers=_NO_STORE,
        )
    return _render(request, "detail", {
        "order": order,
        "notice": request.query_params.get("notice"),
        "error": request.query_params.get("error"),
        "error_field": request.query_params.get("field") or "",
    })


# UC-23 Xác nhận đơn hàng — Main 7–9; E1, E2, E3 (specs/use-cases/ordering/UC-23-confirm-order.md)
@router.post("/orders/{code}/confirm", name="staff_confirm_order")
async def staff_confirm_order(
    request: Request,
    params: Annotated[schemas.OrderCodePath, Path()],
    employee: Employee,
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        await service.confirm_order(db, params.code, employee.account_key)
    except (LookupError, ValueError) as exc:
        return _detail_redirect(request, params.code, error=str(exc))
    except Exception:
        return _detail_redirect(request, params.code, error="Xác nhận không thành công.")
    return _detail_redirect(request, params.code, notice="Đã xác nhận đơn hàng.")


# UC-22 Hủy đơn hàng — Main 2–5; 2a; E2, E3, E5, E6 (specs/use-cases/ordering/UC-22-cancel-order.md)
@router.post("/orders/{code}/cancel", name="staff_cancel_order")
async def staff_cancel_order(
    request: Request,
    params: Annotated[schemas.OrderCodePath, Path()],
    employee: Employee,
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    form = await request.form()
    raw = form.get("reason")
    reason = raw if isinstance(raw, str) else ""
    try:
        reason = schemas.StaffCancelBody(reason=reason).reason
    except ValidationError as exc:
        return _detail_redirect(request, params.code, error=_reason_message(exc), error_field="reason")
    try:
        await service.cancel_order_by_staff(db, params.code, employee.account_key, reason)
    except CancelReasonError as exc:
        return _detail_redirect(request, params.code, error=str(exc), error_field="reason")
    except (LookupError, ValueError) as exc:
        return _detail_redirect(request, params.code, error=str(exc))
    except Exception:
        return _detail_redirect(request, params.code, error="Hủy đơn không thành công.")
    return _detail_redirect(request, params.code, notice="Đã hủy đơn hàng.")


# UC-40 Bàn giao đơn cho vận chuyển — Main 2–5; E1, E2 (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
@router.post("/orders/{code}/handoff", name="staff_handoff_order")
async def staff_handoff_order(
    request: Request,
    params: Annotated[schemas.OrderCodePath, Path()],
    employee: Employee,
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        await service.handoff_order(db, params.code, employee.account_key)
    except (LookupError, ValueError) as exc:
        return _detail_redirect(request, params.code, error=str(exc))
    except Exception:
        return _detail_redirect(request, params.code, error="Bàn giao không thành công.")
    return _detail_redirect(request, params.code, notice="Đã bàn giao vận chuyển.")


# UC-27 Xem hóa đơn — Main 1–4; E2 (specs/use-cases/ordering/UC-27-view-invoice.md)
@router.get("/orders/{code}/invoice", response_class=HTMLResponse, name="staff_view_invoice")
async def staff_view_invoice(
    request: Request,
    params: Annotated[schemas.OrderCodePath, Path()],
    _employee: Employee,
    db=Depends(_db),
    from_: Annotated[str | None, Query(alias="from")] = None,
):
    try:
        invoice = await service.get_staff_invoice(db, params.code)
    except LookupError as exc:
        return _render(request, "missing", {"message": str(exc)}, 404)
    source = (from_ or "").strip().lower()
    if source not in {"invoices", "order"}:
        source = "order"
    active = "invoices" if source == "invoices" else "orders"
    return _render(
        request,
        "invoice",
        {"invoice": invoice, "invoice_from": source},
        active_nav=active,
    )


@router.get("/orders/{code}/invoice.pdf", name="staff_invoice_pdf")
async def staff_invoice_pdf(
    params: Annotated[schemas.OrderCodePath, Path()],
    _employee: Employee,
    db=Depends(_db),
):
    try:
        invoice = await service.get_staff_invoice(db, params.code)
    except LookupError as exc:
        return HTMLResponse(str(exc), status_code=404, headers=_NO_STORE)
    try:
        payload = invoice_pdf.build_invoice_pdf(invoice)
    except Exception:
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
