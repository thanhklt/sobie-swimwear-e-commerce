"""Route storefront và portal cho hủy đơn (UC-22)."""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering import cancellation_service as service
from app.modules.ordering.schemas import EmployeeOrdersQuery, OrderCodeParams
from app.security.session import require_roles
from app.shared.web.rendering import templates


router = APIRouter(tags=["ordering"])
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_CUSTOMER = Annotated[AuthenticatedSession, Depends(require_roles(Role.CUSTOMER, login_route="storefront_login"))]
_EMPLOYEE = Annotated[AuthenticatedSession, Depends(require_roles(Role.EMPLOYEE, login_route="portal_login"))]
_ORDER_NOT_FOUND = ("Không tìm thấy đơn hàng", "Không tìm thấy đơn hàng.")


def _order_redirect(request: Request, route: str, code: str, params: dict[str, str]):
    path = request.url_for(route, order_code=code).path
    return RedirectResponse(f"{path}?{urlencode(params)}", status_code=303, headers=_NO_STORE)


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


@router.get("/admin/orders", response_class=HTMLResponse)
async def employee_orders(
    request: Request, query: Annotated[EmployeeOrdersQuery, Query()], _actor: _EMPLOYEE
):
    orders = await service.list_employee_orders(request.app.state.shopping_session_factory, query.page)
    return templates.TemplateResponse(request, "ordering/employee_orders.html", orders, headers=_NO_STORE)


async def _employee_detail(
    request: Request, code: str, *, reason: str = "", reason_error: str | None = None,
):
    from app.modules.ordering import invoice_service

    session_factory = request.app.state.shopping_session_factory
    order = await service.get_employee_order(session_factory, code)
    if order is None:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    invoice_id = await invoice_service.staff_invoice_id_for_order(session_factory, code) if order["delivered"] else None
    return templates.TemplateResponse(
        request,
        "ordering/employee_order_detail.html",
        {
            "order": order,
            "invoice_id": invoice_id,
            "cancelled": request.query_params.get("cancelled") == "1",
            "cancel_error": request.query_params.get("cancel_error"),
            "reason": reason,
            "reason_error": reason_error,
        },
        status_code=422 if reason_error else 200,
        headers=_NO_STORE,
    )


@router.get("/admin/orders/{order_code}", response_class=HTMLResponse)
async def employee_order_detail(
    request: Request, params: Annotated[OrderCodeParams, Path()], _actor: _EMPLOYEE
):
    return await _employee_detail(request, params.order_code)


@router.post("/admin/orders/{order_code}/cancel", response_class=HTMLResponse)
async def employee_cancel_order(
    request: Request, params: Annotated[OrderCodeParams, Path()], actor: _EMPLOYEE,
    reason: Annotated[str, Form()] = "",
):
    try:
        await service.cancel_order(
            request.app.state.shopping_session_factory, params.order_code, actor=actor, reason=reason,
        )
    except service.OrderNotFound:
        return await render_not_found_page(request, *_ORDER_NOT_FOUND)
    except service.CancellationReasonError as exc:
        return await _employee_detail(request, params.order_code, reason=reason[:500], reason_error=str(exc))
    except service.CancellationError as exc:
        return _order_redirect(
            request, "employee_order_detail", params.order_code, {"cancel_error": str(exc)},
        )
    return _order_redirect(request, "employee_order_detail", params.order_code, {"cancelled": "1"})


for route in ("customer_cancel_order", "employee_order_detail", "employee_cancel_order"):
    register_validation_page(route, *_ORDER_NOT_FOUND)
