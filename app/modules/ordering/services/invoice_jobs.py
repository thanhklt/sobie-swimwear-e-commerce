"""UC-26 tự xuất hóa đơn khi đơn sang Giao thành công (mã HD-<order_code>, snapshot).

Job nền (`jobs.py`) và `shipping_status` gọi `process_pending_invoice`.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity import facade as identity_facade
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.services import customer_orders


logger = logging.getLogger(__name__)
_INVOICE_RETRY_DELAY = timedelta(seconds=30)


async def _build_invoice_snapshot(db, order: dict) -> dict:
    lines = await order_repository.read_order_details_for_delivery(db, order["order_key"])
    variants = await catalog_facade.invoice_variant_details(
        db, [line["order_detail_variant_key"] for line in lines]
    )
    items = []
    subtotal = 0
    for line in lines:
        variant = variants.get(line["order_detail_variant_key"], {})
        amounts = customer_orders.net_line_amounts(line)
        subtotal += amounts["original_unit_price"] * amounts["quantity"]
        groups = amounts["unit_price_groups"]
        items.append({
            "product_name": variant.get("product_name", "Sản phẩm"),
            "variant_id": variant.get("variant_id"),
            "color": variant.get("color_name"),
            "size": variant.get("size_name"),
            "image_url": variant.get("image_url"),
            "unit_price": amounts["original_unit_price"],
            "discounted_unit_price": groups[0]["unit_price"] if len(groups) == 1 else None,
            "unit_price_groups": groups,
            "quantity": amounts["quantity"],
            "discount_amount": amounts["line_discount"],
            "line_total": amounts["line_total"],
        })
    order_discount = int(order["order_discount_amount"] or 0)
    shipping_fee = int(order["order_shipping_fee"])
    total_payment = int(order["order_total_price"])
    return {
        "order_code": order["order_code"],
        "created_at": datetime.now(UTC).isoformat(),
        "items": items,
        "subtotal": subtotal,
        "product_discount": max(0, subtotal - (total_payment - shipping_fee + order_discount)),
        "order_discount": order_discount,
        "shipping_fee": shipping_fee,
        "total_payment": total_payment,
        "customer": {
            "name": order["order_customer_name"],
            "phone": order["order_customer_phone_number"],
            "address": ", ".join(
                filter(
                    None,
                    [
                        order["order_customer_house_number"],
                        order["order_customer_ward"],
                        order["order_customer_city"],
                        order.get("order_customer_country"),
                    ],
                )
            ),
            "email": await identity_facade.account_email(db, order["order_account_key"]),
        },
        "payment_method": order["payment_name"],
        "payment_status": order["order_payment_status"],
    }


async def process_pending_invoice(db, *, order_key: UUID | None = None) -> bool:
    """Claim one task and retain it for another attempt if issuing the invoice fails."""
    async with transaction(db):
        job = await invoice_repository.read_a_invoice_job_for_update(db, order_key=order_key)
        if job is None:
            return False
        key = job.invoice_job_order_key
        try:
            async with db.begin_nested():
                if not await invoice_repository.read_a_invoice_exists_for_order(db, key):
                    order = await order_repository.read_a_delivered_order(db, key)
                    snapshot = await _build_invoice_snapshot(db, order)
                    await invoice_repository.create_a_invoice(db, order, snapshot)
        except Exception:
            await invoice_repository.update_a_invoice_job_retry_at(db, job, datetime.now(UTC) + _INVOICE_RETRY_DELAY)
            logger.exception("Invoice issuance failed for order %s; scheduled another attempt", key)
        else:
            await invoice_repository.delete_a_invoice_job(db, job)
    return True
