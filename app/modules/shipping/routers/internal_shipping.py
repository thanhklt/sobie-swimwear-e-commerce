"""API nội bộ cho trang giả lập vận chuyển UC-36."""

from secrets import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import Config
from app.modules.shipping.errors import ShippingStatusConflict
from app.modules.shipping.schemas import (
    ShippingActionRequest,
    ShippingOrderList,
    ShippingStatusUpdateResult,
    SimulatorOrdersQuery,
)
from app.modules.shipping.services import simulator as simulator_service

router = APIRouter(prefix="/api/v1/internal/shipping", tags=["shipping"])
SIMULATOR_ORDERS_PATH = "/api/v1/internal/shipping/orders"
SIMULATOR_STATUS_PATH = "/api/v1/internal/shipping/status"
_simulator_bearer = HTTPBearer(auto_error=False)


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _require_simulator(credentials: HTTPAuthorizationCredentials | None = Depends(_simulator_bearer)) -> None:
    token = Config.SHIPPING_MOCK_TOKEN
    if not token or credentials is None or not compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(
            status_code=401,
            detail="Không có quyền truy cập API vận chuyển.",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )


@router.get("/orders", dependencies=[Depends(_require_simulator)], include_in_schema=False)
async def simulator_orders(
    response: Response, query: Annotated[SimulatorOrdersQuery, Query()], db=Depends(_db),
) -> ShippingOrderList:
    response.headers["Cache-Control"] = "no-store"
    return ShippingOrderList(
        orders=await simulator_service.list_simulator_orders(db, q=query.q, status=query.status)
    )


@router.post("/status", dependencies=[Depends(_require_simulator)], include_in_schema=False)
async def simulator_update(
    payload: ShippingActionRequest, response: Response, db=Depends(_db),
) -> ShippingStatusUpdateResult:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await simulator_service.update_simulator_status(db, payload.order_code, payload.action)
    except ShippingStatusConflict as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "error": str(exc),
                "status": exc.status,
                "status_label": exc.status_label,
                "is_terminal": exc.status in simulator_service.TERMINAL_STATUSES,
            },
            headers={"Cache-Control": "no-store"},
        ) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc), headers={"Cache-Control": "no-store"}) from exc
