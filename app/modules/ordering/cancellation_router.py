"""Route storefront và portal cho hủy đơn (UC-22) và danh sách đơn Nhân viên (UC-23)."""

from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit

from fastapi import APIRouter, Depends, Form, Path, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import cancellation_service as service
from app.modules.ordering import staff_portal_service as portal
from app.modules.ordering.cancellation_service import CUSTOMER_CANCELLATION_MESSAGES
from app.modules.ordering.schemas import OrderCodeParams, StaffOrdersQuery
from app.security.origin import has_allowed_origin
from app.security.session import require_roles
from app.shared.web.rendering import templates


router = APIRouter(tags=["ordering"])
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_customer_auth = require_roles(Role.CUSTOMER, login_route="storefront_login")
_employee_auth = require_roles(Role.EMPLOYEE, login_route="portal_login")
_CUSTOMER = Annotated[AuthenticatedSession, Depends(_customer_auth)]
_EMPLOYEE = Annotated[AuthenticatedSession, Depends(_employee_auth)]
_ORDER_NOT_FOUND = ("Không tìm thấy đơn hàng", "Không tìm thấy đơn hàng.")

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
}


def _order_redirect(request: Request, route: str, code: str, params: dict[str, str]):
    path = request.url_for(route, order_code=code).path
    return RedirectResponse(f"{path}?{urlencode(params)}", status_code=303, headers=_NO_STORE)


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


def _reason_message(exc: ValidationError) -> str:
    message = exc.errors()[0].get("msg") or "Tham số không hợp lệ."
    prefix = "Value error, "
    return message[len(prefix):] if message.startswith(prefix) else message


def _notice_text(request: Request) -> str | None:
    code = (request.query_params.get("notice") or "").strip()
    return NOTICE_MESSAGES.get(code)


def _error_text(request: Request) -> str | None:
    code = (request.query_params.get("error") or "").strip()
    if not code:
        return None
    return ERROR_MESSAGES.get(code)


@router.post("/api/v1/ordering/orders/{order_code}/cancel", response_class=HTMLResponse)
async def customer_cancel_order(
    request: Request, params: Annotated[OrderCodeParams, Path()], actor: _CUSTOMER
):
    try:
        await service.cancel_order(request.app.state.shopping_session_factory, params.order_code, actor=actor)
    except service.OrderNotFound:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    except service.CancellationError as exc:
        return _order_redirect(
            request, "customer_order_detail", params.order_code, {"cancel_error": exc.code},
        )
    return _order_redirect(request, "customer_order_detail", params.order_code, {"cancelled": "1"})


@router.get("/admin/orders", response_class=HTMLResponse, name="employee_orders")
async def employee_orders(
    request: Request, _actor: _EMPLOYEE,
):
    return await _render_orders(
        request, request.query_params.multi_items(),
        htmx=request.headers.get("HX-Request") == "true",
    )


async def _render_orders(
    request: Request, query_items, *, htmx: bool, status_code: int = 200, extra: dict | None = None,
):
    """Trang main–sub: danh sách đơn bên trái, chi tiết đơn đang chọn bên phải."""
    session_factory = request.app.state.shopping_session_factory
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
        page = await portal.list_staff_orders(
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
        page = portal.empty_staff_orders_page({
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
    selected_order = await portal.get_staff_order(session_factory, selected) if selected else None
    action_notice, action_error = _staff_detail_flash(request)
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
    template = "ordering/staff/_orders_results.html" if htmx else "ordering/staff/orders.html"
    return templates.TemplateResponse(
        request, template, context, status_code=status_code, headers=_NO_STORE,
    )


def _staff_detail_flash(request: Request) -> tuple[str | None, str | None]:
    notice = _notice_text(request)
    if request.query_params.get("cancelled") == "1":
        notice = notice or NOTICE_MESSAGES["cancelled"]
    error = _error_text(request)
    cancel_code = (request.query_params.get("cancel_error") or "").strip()
    if cancel_code and not error:
        error = CUSTOMER_CANCELLATION_MESSAGES.get(cancel_code) or ERROR_MESSAGES.get(
            cancel_code, "Hủy đơn không thành công. Vui lòng thử lại.",
        )
    return notice, error


@router.get("/admin/orders/{order_code}", name="employee_order_detail")
async def employee_order_detail(
    request: Request, params: Annotated[OrderCodeParams, Path()], _actor: _EMPLOYEE,
):
    code = params.order_code.upper()
    if not await portal.staff_order_exists(request.app.state.shopping_session_factory, code):
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    flash = [
        (key, value) for key, value in request.query_params.multi_items()
        if key in {"notice", "error", "cancel_error", "cancelled"}
    ]
    path = request.url_for("employee_orders").path
    return RedirectResponse(
        f"{path}?{urlencode([('selected', code), *flash])}", status_code=303, headers=_NO_STORE,
    )


@router.post("/admin/orders/{order_code}/confirm", name="employee_confirm_order")
async def employee_confirm_order(
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    actor: _EMPLOYEE,
    next_url: Annotated[str, Form(alias="next")] = "",
):
    if not has_allowed_origin(request):
        return HTMLResponse(ERROR_MESSAGES["forbidden"], status_code=403, headers=_NO_STORE)
    code = params.order_code
    try:
        await portal.confirm_order(request.app.state.shopping_session_factory, code, actor.account_key)
    except LookupError:
        return _action_redirect(request, code, {"error": "not_found"}, next_url)
    except ValueError as exc:
        message = str(exc)
        error_code = "unpaid_qr" if "thanh toán" in message.lower() else "not_pending"
        if "Chưa xử lý" in message or "không còn" in message.lower():
            error_code = "not_pending"
        return _action_redirect(request, code, {"error": error_code}, next_url)
    except (RuntimeError, SQLAlchemyError):
        return _action_redirect(request, code, {"error": "confirm_failed"}, next_url)
    return _action_redirect(request, code, {"notice": "confirmed"}, next_url)


@router.post("/admin/orders/{order_code}/cancel", response_class=HTMLResponse, name="employee_cancel_order")
async def employee_cancel_order(
    request: Request, params: Annotated[OrderCodeParams, Path()], actor: _EMPLOYEE,
    reason: Annotated[str, Form()] = "",
    next_url: Annotated[str, Form(alias="next")] = "",
):
    code = params.order_code
    try:
        await service.cancel_order(
            request.app.state.shopping_session_factory, code, actor=actor, reason=reason,
        )
    except service.OrderNotFound:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    except service.CancellationReasonError as exc:
        # Mở lại trang danh sách đang xem, chọn đơn này và bật lại hộp thoại lý do hủy kèm lỗi.
        return await _render_orders(
            request, [*_next_list_params(request, next_url), ("selected", code)],
            htmx=False, status_code=422,
            extra={"reason": reason, "reason_error": str(exc)},
        )
    except service.CancellationError as exc:
        return _action_redirect(request, code, {"cancel_error": exc.code}, next_url)
    return _action_redirect(request, code, {"notice": "cancelled"}, next_url)


@router.post("/admin/orders/{order_code}/handoff", name="employee_handoff_order")
async def employee_handoff_order(
    request: Request,
    params: Annotated[OrderCodeParams, Path()],
    actor: _EMPLOYEE,
    next_url: Annotated[str, Form(alias="next")] = "",
):
    if not has_allowed_origin(request):
        return HTMLResponse(ERROR_MESSAGES["forbidden"], status_code=403, headers=_NO_STORE)
    code = params.order_code
    try:
        await portal.handoff_order(
            request.app.state.shopping_session_factory, code, actor.account_key,
        )
    except LookupError:
        return _action_redirect(request, code, {"error": "not_found"}, next_url)
    except ValueError:
        return _action_redirect(request, code, {"error": "handoff_failed"}, next_url)
    return _action_redirect(request, code, {"notice": "handed_off"}, next_url)


for route in (
    "customer_cancel_order",
    "employee_order_detail",
    "employee_cancel_order",
    "employee_confirm_order",
    "employee_handoff_order",
):
    register_validation_page(route, *_ORDER_NOT_FOUND)