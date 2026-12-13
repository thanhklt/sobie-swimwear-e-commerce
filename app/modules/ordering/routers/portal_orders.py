"""Đơn hàng trên portal Nhân viên: /portal/ordering/orders/...

UC-23 danh sách và xác nhận, UC-22 Nhân viên hủy, UC-40 bàn giao, UC-27 tải PDF hóa đơn.
"""

from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import errors
from app.modules.ordering.presenters import invoice_pdf
from app.modules.ordering.routers._portal import _NO_STORE, _reason_message
from app.modules.ordering.schemas import (
    OrderCodeParams,
    StaffOrderActionForm,
    StaffOrderCancelForm,
    StaffOrderFlashQuery,
    StaffOrdersPageQuery,
    StaffOrdersQuery,
)
from app.modules.ordering.services import cancellation, invoices, staff_orders
from app.modules.shipping import facade as shipping_facade
from app.security.origin import has_allowed_origin
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/ordering/orders", tags=["ordering"])
_employee_auth = require_roles(Role.EMPLOYEE, login_route="portal_login")
_EMPLOYEE = Annotated[AuthenticatedSession, Depends(_employee_auth)]
_ORDER_NOT_FOUND = ("Không tìm thấy đơn hàng", "Không tìm thấy đơn hàng.")
_INVOICE_NOT_FOUND = ("Không tìm thấy hóa đơn", "Không tìm thấy hóa đơn.")

NOTICE_MESSAGES = {
    "confirmed": "Đã xác nhận đơn hàng.",
    "cancelled": "Đã hủy đơn hàng.",
    "handed_off": "Đã bàn giao vận chuyển.",
}
ERROR_MESSAGES = {
    "confirm_failed": "Xác nhận không thành công.",
    "unpaid_qr": "Đơn chưa được thanh toán",
    "not_pending": "Đơn không còn ở trạng thái Chưa xử lý.",
    "not_found": "Không tìm thấy đơn hàng.",
    "forbidden": "Yêu cầu không hợp lệ.",
    "handoff_failed": "Không bàn giao được. Chỉ bàn giao khi đơn Đã xác nhận.",
    "carrier_unavailable": "Không thể kết nối hệ thống GHTK, vui lòng thử lại.",
}


def _safe_list_next(request: Request, value: str | None) -> str | None:
    """Chỉ nhận đường dẫn nội bộ của trang danh sách đơn, không nhận URL ngoài."""
    raw = (value or "").strip()
    if not raw or "\\" in raw:
        return None
    parts = urlsplit(raw)
    if parts.scheme or parts.netloc or parts.path != request.url_for("employee_orders").path:
        return None
    return raw


def _next_list_params(request: Request, next_url: str | None) -> list[tuple[str, str]]:
    target = _safe_list_next(request, next_url)
    if target is None:
        return []
    return [
        (key, value) for key, value in parse_qsl(urlsplit(target).query, keep_blank_values=True)
        if key not in {"notice", "error", "cancel_error", "selected"}
    ]


def _action_redirect(
    request: Request, code: str, params: dict[str, str], next_url: str | None,
):
    """Quay về danh sách đơn, giữ bộ lọc + trang trong `next` và chọn lại đúng đơn vừa thao tác."""
    query = urlencode([*_next_list_params(request, next_url), ("selected", code), *params.items()])
    path = request.url_for("employee_orders").path
    return RedirectResponse(f"{path}?{query}", status_code=303, headers=_NO_STORE)


def _staff_detail_flash(flash: StaffOrderFlashQuery | None) -> tuple[str | None, str | None]:
    if flash is None:
        return None, None
    notice = NOTICE_MESSAGES.get((flash.notice or "").strip())
    if flash.cancelled == "1":
        notice = notice or NOTICE_MESSAGES["cancelled"]
    error_code = (flash.error or "").strip()
    error = ERROR_MESSAGES.get(error_code) if error_code else None
    cancel_code = (flash.cancel_error or "").strip()
    if cancel_code and not error:
        error = errors.CUSTOMER_CANCELLATION_MESSAGES.get(cancel_code) or ERROR_MESSAGES.get(
            cancel_code, "Hủy đơn không thành công. Vui lòng thử lại.",
        )
    return notice, error


# UC-23 Xác nhận đơn hàng — danh sách main–sub (specs/use-cases/ordering/UC-23-confirm-order.md)
@router.get("", response_class=HTMLResponse, name="employee_orders")
async def employee_orders(
    session_factory: SessionFactoryDep,
    request: Request, _actor: _EMPLOYEE, query: Annotated[StaffOrdersPageQuery, Query()],
):
    return await _render_orders(
        session_factory,
        request, query.list_items(), flash=query,
        htmx=request.headers.get("HX-Request") == "true",
    )


async def _render_orders(
    session_factory,
    request: Request, query_items: list[tuple[str, str]], *, flash: StaffOrderFlashQuery | None, htmx: bool,
    status_code: int = 200, extra: dict | None = None,
):
    """Trang main–sub: danh sách đơn bên trái, chi tiết đơn đang chọn bên phải."""
    raw = dict(query_items)
    error = None
    try:
        order_query = StaffOrdersQuery.model_validate(
            {
                key: value
                for key, value in query_items
                if key not in {"view", "payment", "payment_status", "notice", "error", "cancel_error"}
            }
        )
        page = await staff_orders.list_staff_orders(
            session_factory,
            status=order_query.status,
            preset=order_query.preset,
            date_from=order_query.date_from,
            date_to=order_query.date_to,
            q=order_query.q,
            page=order_query.page,
            amount_preset=order_query.amount_preset,
            amount_from=order_query.amount_from,
            amount_to=order_query.amount_to,
            payment_method=order_query.payment_method,
            selected=order_query.selected,
        )
    except (ValidationError, ValueError) as exc:
        error = _reason_message(exc) if isinstance(exc, ValidationError) else str(exc)
        page = staff_orders.empty_staff_orders_page({
            "status": raw.get("status") or "",
            "payment_method": raw.get("payment_method") or "",
            "preset": raw.get("preset") or "all",
            "date_from": raw.get("date_from") or "",
            "date_to": raw.get("date_to") or "",
            "q": raw.get("q") or "",
            "amount_preset": raw.get("amount_preset") or "all",
            "amount_from": raw.get("amount_from") or "",
            "amount_to": raw.get("amount_to") or "",
        })
    selected = page.get("selected") or ""
    selected_order = await staff_orders.get_staff_order(session_factory, selected) if selected else None
    action_notice, action_error = _staff_detail_flash(flash)
    query = urlencode([(key, value) for key, value in query_items if key not in {"notice", "error", "cancel_error"}])
    context = {
        **page, "error": error, "htmx": htmx, "active_nav": "orders",
        "action_notice": action_notice, "action_error": action_error,
        "selected_order": selected_order,
        "selected_missing": selected if selected and selected_order is None else None,
        "list_next": request.url_for("employee_orders").path + (f"?{query}" if query else ""),
        "reason": "", "reason_error": None,
        **(extra or {}),
    }
    template = "ordering/portal/orders/_results.html" if htmx else "ordering/portal/orders/list.html"
    return templates.TemplateResponse(
        request, template, context, status_code=status_code, headers=_NO_STORE,
    )


# Liên kết cũ tới chi tiết đơn: chuyển sang danh sách với ?selected={mã}
@router.get("/{order_code}", name="employee_order_detail")
async def employee_order_detail(
    session_factory: SessionFactoryDep,
    request: Request, params: Annotated[OrderCodeParams, Path()], _actor: _EMPLOYEE,
    flash: Annotated[StaffOrderFlashQuery, Query()],
):
    code = params.order_code.upper()
    if not await staff_orders.staff_order_exists(session_factory, code):
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    path = request.url_for("employee_orders").path
    return RedirectResponse(
        f"{path}?{urlencode([('selected', code), *flash.flash_items()])}", status_code=303, headers=_NO_STORE,
    )


# UC-23 Xác nhận đơn hàng
@router.post("/{order_code}/confirm", name="employee_confirm_order")
async def employee_confirm_order(
    session_factory: SessionFactoryDep,
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    actor: _EMPLOYEE,
    form: Annotated[StaffOrderActionForm, Form()],
):
    if not has_allowed_origin(request):
        return HTMLResponse(ERROR_MESSAGES["forbidden"], status_code=403, headers=_NO_STORE)
    code = params.order_code
    try:
        await staff_orders.confirm_order(session_factory, code, actor.account_key)
    except LookupError:
        return _action_redirect(request, code, {"error": "not_found"}, form.next_url)
    except ValueError as exc:
        message = str(exc)
        error_code = "unpaid_qr" if "thanh toán" in message.lower() else "not_pending"
        if "Chưa xử lý" in message or "không còn" in message.lower():
            error_code = "not_pending"
        return _action_redirect(request, code, {"error": error_code}, form.next_url)
    except (RuntimeError, SQLAlchemyError):
        return _action_redirect(request, code, {"error": "confirm_failed"}, form.next_url)
    return _action_redirect(request, code, {"notice": "confirmed"}, form.next_url)


# UC-22 Hủy đơn hàng — Nhân viên hủy kèm lý do (specs/use-cases/ordering/UC-22-cancel-order.md)
@router.post("/{order_code}/cancel", response_class=HTMLResponse, name="employee_cancel_order")
async def employee_cancel_order(
    session_factory: SessionFactoryDep,
    request: Request, params: Annotated[OrderCodeParams, Path()], actor: _EMPLOYEE,
    form: Annotated[StaffOrderCancelForm, Form()],
):
    code = params.order_code
    try:
        await cancellation.cancel_order(
            session_factory, code, actor=actor, reason=form.reason,
        )
    except errors.OrderNotFound:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    except errors.CancellationReasonError as exc:
        # Mở lại trang danh sách đang xem, chọn đơn này và bật lại hộp thoại lý do hủy kèm lỗi.
        return await _render_orders(
            session_factory,
            request, [*_next_list_params(request, form.next_url), ("selected", code)],
            flash=None, htmx=False, status_code=422,
            extra={"reason": form.reason, "reason_error": str(exc)},
        )
    except errors.CancellationError as exc:
        return _action_redirect(request, code, {"cancel_error": exc.code}, form.next_url)
    return _action_redirect(request, code, {"notice": "cancelled"}, form.next_url)


# UC-40 Bàn giao vận chuyển
@router.post("/{order_code}/handoff", name="employee_handoff_order")
async def employee_handoff_order(
    session_factory: SessionFactoryDep,
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    actor: _EMPLOYEE,
    form: Annotated[StaffOrderActionForm, Form()],
):
    if not has_allowed_origin(request):
        return HTMLResponse(ERROR_MESSAGES["forbidden"], status_code=403, headers=_NO_STORE)
    code = params.order_code
    try:
        await staff_orders.handoff_order(
            session_factory, code, actor.account_key,
        )
    except LookupError:
        return _action_redirect(request, code, {"error": "not_found"}, form.next_url)
    except shipping_facade.ShippingCarrierError:
        return _action_redirect(request, code, {"error": "carrier_unavailable"}, form.next_url)
    except ValueError:
        return _action_redirect(request, code, {"error": "handoff_failed"}, form.next_url)
    return _action_redirect(request, code, {"notice": "handed_off"}, form.next_url)


# UC-27 Xem hóa đơn — Nhân viên tải PDF (specs/use-cases/ordering/UC-27-view-invoice.md)
@router.get("/{order_code}/invoice.pdf", name="employee_invoice_pdf")
async def employee_invoice_pdf(
    session_factory: SessionFactoryDep,
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    _actor: _EMPLOYEE,
):
    try:
        invoice = await invoices.get_staff_invoice_by_order(
            session_factory, params.order_code,
        )
    except LookupError:
        return HTMLResponse(_INVOICE_NOT_FOUND[1], status_code=404, headers=_NO_STORE)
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


for route in (
    "employee_order_detail",
    "employee_cancel_order",
    "employee_confirm_order",
    "employee_handoff_order",
):
    register_validation_page(route, *_ORDER_NOT_FOUND)
register_validation_page("employee_invoice_pdf", *_INVOICE_NOT_FOUND)
