"""Webhook nhận cập nhật trạng thái giao hàng từ hệ thống GHTK (UC-36)."""

from secrets import compare_digest

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config.settings import Config
from app.database.dependencies import SessionFactoryDep
from app.modules.shipping.errors import ShippingStatusConflict
from app.modules.shipping.schemas import (
    ShippingActionRequest,
    ShippingStatusUpdateResult,
)
from app.modules.shipping.services import simulator as simulator_service

WEBHOOK_SHIPPING_PATH = "/api/v1/webhooks/shipping"
router = APIRouter(tags=["shipping"])
_carrier_bearer = HTTPBearer(auto_error=False)


def _require_carrier(credentials: HTTPAuthorizationCredentials | None = Depends(_carrier_bearer)) -> None:
    token = Config.SHIPPING_MOCK_TOKEN
    if not token or credentials is None or not compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(
            status_code=401,
            detail="Không có quyền truy cập webhook vận chuyển.",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )


@router.post(WEBHOOK_SHIPPING_PATH, dependencies=[Depends(_require_carrier)], name="shipping_webhook")
async def shipping_webhook(
    session_factory: SessionFactoryDep,
    payload: ShippingActionRequest,
    response: Response,
) -> ShippingStatusUpdateResult:
    response.headers["Cache-Control"] = "no-store"
    try:
        return await simulator_service.update_simulator_status(session_factory, payload.order_code, payload.action)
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
