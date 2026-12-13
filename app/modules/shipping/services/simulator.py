"""Nhận webhook trạng thái giao hàng từ GHTK; giao ordering xử lý transaction và ghi lịch sử."""

from __future__ import annotations

from app.modules.ordering import facade as ordering
from app.modules.shipping.schemas import (
    ShippingAction,
    ShippingStatusUpdateResult,
)

ACTION_TARGET_STATUS: dict[str, tuple[str, bool]] = {
    "received": ("SHIPPING", False),
    "delivered": ("DELIVERED", True),
    "failed": ("DELIVERY_FAILED", True),
}

TERMINAL_STATUSES = frozenset({"DELIVERED", "DELIVERY_FAILED", "CANCELLED"})


# UC-36 — Nhận webhook cập nhật trạng thái từ GHTK (specs/use-cases/shipping/UC-36-update-shipment-status.md)
async def update_simulator_status(
    session_factory, order_code: str, action: ShippingAction,
) -> ShippingStatusUpdateResult:
    """Áp dụng chuyển trạng thái giao nhận thông qua ordering service."""
    async with session_factory() as db:
        await ordering.update_shipping_status(db, order_code, action)
        new_status, is_terminal = ACTION_TARGET_STATUS[action]
        return ShippingStatusUpdateResult(
            order_code=order_code.strip().upper(),
            status=new_status,
            status_label=ordering.order_status_labels()[new_status],
            is_terminal=is_terminal,
        )
