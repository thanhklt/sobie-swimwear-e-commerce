"""UC-36 cập nhật trạng thái giao hàng; shipping gọi qua facade để khóa đơn, đổi trạng thái
và ghi lịch sử trong cùng transaction. UC-35 hoàn tồn khi giao không thành công.
"""

from __future__ import annotations

import logging

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.inventory import facade as inventory_facade
from app.modules.ordering import errors, statuses
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.services import invoice_jobs


logger = logging.getLogger(__name__)


async def list_shipping_orders(db):
    async with transaction(db):
        rows = await order_repository.read_orders_for_shipping(db)
    return [
        {
            "order_code": row["order_code"],
            "status": row["order_status"],
            "status_label": statuses.ORDER_STATUS_LABELS[row["order_status"]],
        }
        for row in rows
    ]


# UC-36 Cập nhật trạng thái giao hàng — Xóa cache sau khi cộng tồn thành công (specs/use-cases/shipping/UC-36-update-shipment-status.md)
# UC-35 Tự cộng lại tồn kho khi giao không thành công — Hoàn tồn cùng transaction cập nhật đơn (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def update_shipping_status(db, order_code: str, action: str) -> str:
    transitions = {
        "received": ("AWAITING_PICKUP", "SHIPPING"),
        "delivered": ("SHIPPING", "DELIVERED"),
        "failed": ("SHIPPING", "DELIVERY_FAILED"),
    }
    if action not in transitions:
        raise ValueError("Thao tác giao hàng không hợp lệ.")
    old_status, new_status = transitions[action]
    stock_restored = False
    async with transaction(db):
        order = await order_repository.read_a_order_for_shipping_update(db, order_code.strip().upper())
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        if order["order_status"] != old_status:
            raise errors.ShippingStatusConflict(order["order_status"])
        if new_status == "DELIVERY_FAILED":
            lines = await order_repository.read_order_details_for_delivery(db, order["order_key"])
            stock_restored = await inventory_facade.restore_failed_delivery_stock(
                db, [(line["order_detail_variant_key"], line["order_detail_quantity"]) for line in lines]
            )
        if new_status == "DELIVERED":
            await order_repository.update_a_order_cod_paid(db, order["order_key"])
            await invoice_repository.create_a_invoice_job(db, order["order_key"])
        await order_repository.update_a_order_shipping_status(db, order["order_key"], old_status, new_status)
    if new_status == "DELIVERED":
        try:
            await invoice_jobs.process_pending_invoice(db, order_key=order["order_key"])
        except Exception:
            logger.exception("Could not run invoice task for order %s", order_code)
    if stock_restored:
        await catalog_facade.invalidate_product_list()
    return statuses.ORDER_STATUS_LABELS[new_status]
