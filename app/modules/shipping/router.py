"""Bàn giao UC-40 và API cho trang giả lập UC-36."""

from secrets import compare_digest
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import Config
from app.modules.identity.facade import Role
from app.modules.shipping import service
from app.modules.shipping.schemas import ShippingActionRequest, ShippingOrderList, ShippingStatusUpdateResult
from app.security.origin import has_allowed_origin
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(tags=["shipping"])
employee_only = require_roles(Role.EMPLOYEE, login_route="portal_login")
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
SIMULATOR_ORDERS_PATH = "/api/v1/internal/shipping/orders"
SIMULATOR_STATUS_PATH = "/api/v1/internal/shipping/status"
_simulator_bearer = HTTPBearer(auto_error=False)


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)


def _require_simulator(credentials: HTTPAuthorizationCredentials | None = Depends(_simulator_bearer)) -> None:
    token = Config.SHIPPING_MOCK_TOKEN
    if not token or credentials is None or not compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(
            status_code=401,
            detail="Không có quyền truy cập API vận chuyển.",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )


@router.get(SIMULATOR_ORDERS_PATH, dependencies=[Depends(_require_simulator)], include_in_schema=False)
async def simulator_orders(
    response: Response, q: str | None = None, status: str | None = None, db=Depends(_db),
) -> ShippingOrderList:
    response.headers["Cache-Control"] = "no-store"
    return ShippingOrderList(orders=await service.list_simulator_orders(db, q=q, status=status))


@router.post(SIMULATOR_STATUS_PATH, dependencies=[Depends(_require_simulator)], include_in_schema=False)
async def simulator_update(
    payload: ShippingActionRequest, response: Response, db=Depends(_db),
) -> ShippingStatusUpdateResult:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await service.update_simulator_status(db, payload.order_code, payload.action)
    except service.ShippingStatusConflict as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "error": str(exc),
                "status": exc.status,
                "status_label": exc.status_label,
                "is_terminal": exc.status in service.TERMINAL_STATUSES,
            },
            headers={"Cache-Control": "no-store"},
        ) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc), headers={"Cache-Control": "no-store"}) from exc


@router.get("/admin/shipping", response_class=HTMLResponse, name="shipping_handoff")
# UC-40 Bàn giao đơn vận chuyển — Xem danh sách đơn chờ bàn giao (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def shipping_handoff(
    request: Request,
    error: str | None = None,
    q: str | None = None,
    _employee=Depends(employee_only),
    db=Depends(_db),
):
    orders = await service.list_orders_ready_for_handoff(db, q=q)
    return templates.TemplateResponse(
        request,
        "shipping/handoff.html",
        {"orders": orders, "error": error, "q": q or ""},
        headers=_NO_STORE,
    )


@router.post("/admin/shipping/{order_code}/handoff", name="shipping_handoff_order")
async def shipping_handoff_order(
    order_code: str,
    request: Request,
    employee=Depends(employee_only),
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        await service.handoff_order(db, order_code, employee.account_key)
    except LookupError as exc:
        # UC-40 E2 — must stay distinct from E1 status message.
        return RedirectResponse(
            f"/admin/shipping?error={quote(str(exc), safe='')}",
            status_code=303,
            headers=_NO_STORE,
        )
    except ValueError as exc:
        # UC-40 E1 — report actual status (e.g. already "Chờ lấy hàng").
        return RedirectResponse(
            f"/admin/shipping?error={quote(str(exc), safe='')}",
            status_code=303,
            headers=_NO_STORE,
        )
    return RedirectResponse("/admin/shipping", status_code=303, headers=_NO_STORE)
