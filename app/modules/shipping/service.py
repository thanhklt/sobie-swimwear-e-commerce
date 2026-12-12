"""Public shipping workflows delegated to the ordering module."""

from __future__ import annotations

from typing import get_args

from app.modules.ordering import facade as ordering
from app.modules.ordering.facade import ShippingStatusConflict as ShippingStatusConflict
from app.modules.shipping.schemas import (
    ShippingAction,
    ShippingOrderView,
    ShippingStatus,
    ShippingStatusUpdateResult,
)

ACTION_TARGET_STATUS: dict[str, tuple[str, bool]] = {
    "received": ("SHIPPING", False),
    "delivered": ("DELIVERED", True),
    "failed": ("DELIVERY_FAILED", True),
}

TERMINAL_STATUSES = frozenset({"DELIVERED", "DELIVERY_FAILED", "CANCELLED"})
FAILED_DELIVERY_LABEL = "Giao hàng thất bại"


def _match_order_code(order_code: str, query: str | None) -> bool:
    if not query:
        return True
    needle = query.strip().upper()
    if not needle:
        return True
    hay = order_code.upper()
    return hay == needle or needle in hay


# UC-36 Cập nhật trạng thái giao hàng — Danh sách đơn trên trang giả lập (specs/use-cases/shipping/UC-36-update-shipment-status.md)
async def list_simulator_orders(db, *, q: str | None = None, status: str | None = None):
    """Return only public order codes and statuses for UC-36, optionally filtered."""
    rows = await ordering.list_shipping_orders(db)
    views = [ShippingOrderView.model_validate(row).model_dump() for row in rows]
    if status in get_args(ShippingStatus):
        views = [row for row in views if row["status"] == status]
    if q:
        views = [row for row in views if _match_order_code(row["order_code"], q)]
    for row in views:
        if row["status"] == "DELIVERY_FAILED":
            row["status_label"] = FAILED_DELIVERY_LABEL
    return views


# UC-36 Cập nhật trạng thái giao hàng — Nhận hàng / đã giao / giao thất bại (specs/use-cases/shipping/UC-36-update-shipment-status.md)
async def update_simulator_status(db, order_code: str, action: ShippingAction) -> ShippingStatusUpdateResult:
    """Apply a carrier status transition through the ordering service."""
    status_label = await ordering.update_shipping_status(db, order_code, action)
    new_status, is_terminal = ACTION_TARGET_STATUS[action]
    return ShippingStatusUpdateResult(
        order_code=order_code.strip().upper(),
        status=new_status,
        status_label=FAILED_DELIVERY_LABEL if new_status == "DELIVERY_FAILED" else status_label,
        is_terminal=is_terminal,
    )


# UC-40 Bàn giao đơn cho vận chuyển — Danh sách đơn sẵn sàng bàn giao (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def list_orders_ready_for_handoff(db, *, q: str | None = None):
    """Return confirmed orders that employees can hand to a carrier."""
    rows = await ordering.list_confirmed_orders(db)
    if q:
        rows = [row for row in rows if _match_order_code(row["order_code"], q)]
    return rows


# UC-40 Bàn giao đơn cho vận chuyển — Bàn giao một đơn (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def handoff_order(db, order_code: str, employee_key) -> bool:
    """Hand one confirmed order to shipping and record its history."""
    return await ordering.handoff_order(db, order_code, employee_key)
