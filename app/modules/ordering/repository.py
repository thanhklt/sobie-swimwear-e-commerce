"""Truy vấn các bảng thuộc schema ordering.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import String, cast, func, literal, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering import models
from app.modules.ordering.schemas import SalesStats, VariantSales

_BESTSELLER_ORDER_STATUSES = (
    "PENDING",
    "CONFIRMED",
    "AWAITING_PICKUP",
    "SHIPPING",
    "DELIVERED",
)


def _delivered_orders_cte(starts_at: datetime, ends_before: datetime):
    delivered_in_period = (
        select(models.OrderStatusHistory.order_status_history_key)
        .where(
            models.OrderStatusHistory.order_status_history_order_key == models.Order.order_key,
            models.OrderStatusHistory.order_status_history_to_value == "DELIVERED",
            models.OrderStatusHistory.order_status_history_changed_time >= starts_at,
            models.OrderStatusHistory.order_status_history_changed_time < ends_before,
        )
        .correlate(models.Order)
        .exists()
    )
    return (
        select(
            models.Order.order_key,
            (models.Order.order_total_price - models.Order.order_shipping_fee).label("revenue"),
        )
        .where(models.Order.order_status == "DELIVERED", delivered_in_period)
        .cte("delivered")
    )


async def get_sales_stats(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> SalesStats:
    delivered = _delivered_orders_cte(starts_at, ends_before)
    sold_variants = (
        select(
            models.OrderDetail.order_detail_variant_key.label("variant_key"),
            func.sum(models.OrderDetail.order_detail_quantity).label("quantity"),
            func.sum(
                models.OrderDetail.order_detail_quantity * models.OrderDetail.order_detail_cost_price
            ).label("cost"),
        )
        .select_from(models.OrderDetail)
        .join(delivered, models.OrderDetail.order_detail_order_key == delivered.c.order_key)
        .group_by(models.OrderDetail.order_detail_variant_key)
        .cte("sold_variants")
    )
    created_orders = (
        select(models.Order.order_status, func.count().label("quantity"))
        .where(
            models.Order.order_created_date >= starts_at,
            models.Order.order_created_date < ends_before,
        )
        .group_by(models.Order.order_status)
        .cte("created_orders_by_status")
    )

    # Tổng doanh thu trên tập đơn để mỗi đơn được cộng đúng một lần.
    revenue = select(func.coalesce(func.sum(delivered.c.revenue), 0)).scalar_subquery()
    empty_object = literal({}, type_=JSONB())
    units_by_variant = func.coalesce(
        func.jsonb_object_agg(
            cast(sold_variants.c.variant_key, String()),
            sold_variants.c.quantity,
            type_=JSONB(),
        ),
        empty_object,
    )
    orders_by_status = select(
        func.coalesce(
            func.jsonb_object_agg(
                created_orders.c.order_status, created_orders.c.quantity, type_=JSONB()
            ),
            empty_object,
        )
    ).scalar_subquery()
    statement = select(
        revenue.label("revenue"),
        func.coalesce(func.sum(sold_variants.c.cost), 0).label("cost_of_goods"),
        units_by_variant.label("units_by_variant"),
        orders_by_status.label("orders_by_status"),
    ).select_from(sold_variants)
    result = await db.exec(statement)
    row = result.mappings().one()
    return SalesStats(
        revenue=int(row["revenue"]),
        cost_of_goods=int(row["cost_of_goods"]),
        units_by_variant={
            UUID(variant_key): quantity
            for variant_key, quantity in row["units_by_variant"].items()
        },
        orders_by_status=row["orders_by_status"],
    )


async def get_units_sold(
    db: AsyncSession, starts_at: datetime, ends_at: datetime
) -> dict[UUID, VariantSales]:
    statement = (
        select(
            models.OrderDetail.order_detail_variant_key,
            func.sum(models.OrderDetail.order_detail_quantity),
            func.max(models.Order.order_created_date),
        )
        .select_from(models.Order)
        .join(models.OrderDetail, models.OrderDetail.order_detail_order_key == models.Order.order_key)
        .where(
            models.Order.order_created_date >= starts_at,
            models.Order.order_created_date <= ends_at,
            models.Order.order_status.in_(_BESTSELLER_ORDER_STATUSES),
        )
        .group_by(models.OrderDetail.order_detail_variant_key)
    )
    result = await db.exec(statement)
    return {
        variant_key: VariantSales(quantity, latest_order_at)
        for variant_key, quantity, latest_order_at in result
    }


async def get_variant_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    delivered = _delivered_orders_cte(starts_at, ends_before)
    statement = (
        select(
            models.OrderDetail.order_detail_variant_key,
            func.sum(models.OrderDetail.order_detail_net_amount),
        )
        .select_from(models.OrderDetail)
        .join(delivered, models.OrderDetail.order_detail_order_key == delivered.c.order_key)
        .group_by(models.OrderDetail.order_detail_variant_key)
    )
    result = await db.exec(statement)
    return {variant_key: int(amount) for variant_key, amount in result}


async def delivered_variant_sales(db: AsyncSession, since: datetime):
    history = models.OrderStatusHistory
    detail = models.OrderDetail
    deliveries = (
        select(
            history.order_status_history_order_key.label("order_key"),
            func.max(history.order_status_history_changed_time).label("delivered_at"),
        )
        .where(
            history.order_status_history_to_value == "DELIVERED",
            history.order_status_history_changed_time >= since,
        )
        .group_by(history.order_status_history_order_key)
        .subquery()
    )
    query = (
        select(
            detail.order_detail_variant_key.label("variant_key"),
            func.sum(detail.order_detail_quantity).label("quantity"),
            func.max(deliveries.c.delivered_at).label("delivered_at"),
        )
        .join(deliveries, deliveries.c.order_key == detail.order_detail_order_key)
        .group_by(detail.order_detail_variant_key)
    )
    return (await db.exec(query)).all()



async def shipping_orders(db) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_code, order_status
        FROM ordering."order"
        WHERE order_status IN ('AWAITING_PICKUP', 'SHIPPING')
        ORDER BY order_created_date
    '''))
    return [dict(row) for row in result.mappings().all()]


async def shipping_order_for_update(db, order_code: str):
    result = await db.exec(text('''
        SELECT order_key, order_code, order_status, order_payment_status,
               order_shipping_fee, order_total_price, order_discount_amount,
               order_customer_name, order_customer_phone_number,
               order_customer_house_number, order_customer_ward,
               order_customer_city,
               order_account_key, order_payment_key, payment.payment_name
        FROM ordering."order" AS order_row
        JOIN ordering.payment AS payment ON payment.payment_key = order_row.order_payment_key
        WHERE order_code = :order_code FOR UPDATE OF order_row
    '''), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


async def update_shipping_status(db, order_key, old_status: str, new_status: str) -> None:
    await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = :new_status, order_updated_date = now()
        WHERE order_key = :order_key AND order_status = :old_status
    '''), params={"order_key": order_key, "old_status": old_status, "new_status": new_status})
    await db.exec(text('''
        INSERT INTO ordering.order_status_history
            (order_status_history_order_key, order_status_history_from_value,
             order_status_history_to_value, order_status_history_source)
        VALUES (:order_key, :old_status, :new_status, 'SHIPPING_SIMULATOR')
    '''), params={"order_key": order_key, "old_status": old_status, "new_status": new_status})


async def order_lines_for_delivery(db, order_key) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_product_promotion_key
        FROM ordering.order_detail WHERE order_detail_order_key = :order_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def create_delivery_invoice(db, order: dict[str, Any], snapshot: dict[str, Any]) -> None:
    await db.exec(text('''
        UPDATE ordering."order" AS order_row SET order_payment_status = 'PAID'
        WHERE order_key = :order_key AND :payment_name = 'COD' AND EXISTS (
            SELECT 1 FROM ordering.payment
            WHERE payment_key = order_row.order_payment_key AND payment_name = :payment_name
        )
    '''), params={"order_key": order["order_key"], "payment_name": order["payment_name"]})
    await db.exec(text('''
        INSERT INTO ordering.invoice (invoice_id, invoice_order_key, invoice_snapshot_json)
        VALUES (:invoice_id, :order_key, CAST(:snapshot AS jsonb))
        ON CONFLICT (invoice_order_key) DO NOTHING
    '''), params={"invoice_id": f"HD-{order['order_code']}", "order_key": order["order_key"], "snapshot": json.dumps(snapshot, ensure_ascii=False, default=str)})


async def handoff_order(db, order_code: str, employee_key) -> str | None:
    result = await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = 'AWAITING_PICKUP', order_updated_date = now()
        WHERE order_code = :order_code AND order_status = 'CONFIRMED'
        RETURNING order_key
    '''), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    if row is None:
        return None
    await db.exec(text('''
        INSERT INTO ordering.order_status_history
            (order_status_history_order_key, order_status_history_from_value,
             order_status_history_to_value, order_status_history_source,
             order_status_history_changed_by_key)
        VALUES (:order_key, 'CONFIRMED', 'AWAITING_PICKUP', 'EMPLOYEE', :employee_key)
    '''), params={"order_key": row["order_key"], "employee_key": employee_key})
    return str(row["order_key"])


async def order_status_by_code(db, order_code: str) -> str | None:
    result = await db.exec(text('''
        SELECT order_status FROM ordering."order" WHERE order_code = :order_code
    '''), params={"order_code": order_code})
    row = result.first()
    return row[0] if row else None


async def confirmed_orders(db) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_code, order_created_date FROM ordering."order"
        WHERE order_status = 'CONFIRMED' ORDER BY order_created_date
    '''))
    return [dict(row) for row in result.mappings().all()]


async def payment_key_by_name(db, payment_name: str):
    result = await db.exec(text('''
        SELECT payment_key FROM ordering.payment WHERE payment_name = :name
    '''), params={"name": payment_name})
    row = result.first()
    if row is None:
        raise LookupError(f"Không tìm thấy phương thức thanh toán {payment_name}")
    return row[0]


async def order_code_exists(db, order_code: str) -> bool:
    result = await db.exec(text('''
        SELECT 1 FROM ordering."order" WHERE order_code = :code
    '''), params={"code": order_code})
    return result.first() is not None


async def create_customer_order(
    db,
    *,
    order_code,
    account_key,
    payment_key,
    shipping,
    shipping_fee,
    total_price,
    discount_amount=0,
    order_promotion_key=None,
    code_promotion_key=None,
):
    result = await db.exec(text('''
        INSERT INTO ordering."order" (
            order_code, order_account_key, order_payment_key,
            order_order_promotion_key, order_code_promotion_key,
            order_customer_name, order_customer_phone_number,
            order_customer_house_number, order_customer_ward, order_customer_city,
            order_discount_amount, order_shipping_fee, order_total_price,
            order_payment_status, order_status
        ) VALUES (
            :order_code, :account_key, :payment_key,
            :order_promotion_key, :code_promotion_key,
            :name, :phone, :house_number, :ward, :city,
            :discount_amount, :shipping_fee, :total_price,
            'UNPAID', 'PENDING'
        )
        RETURNING order_key, order_code, order_status, order_total_price, order_created_date
    '''), params={
        "order_code": order_code,
        "account_key": account_key,
        "payment_key": payment_key,
        "order_promotion_key": order_promotion_key,
        "code_promotion_key": code_promotion_key,
        "name": shipping["name"],
        "phone": shipping["phone"],
        "house_number": shipping["house_number"],
        "ward": shipping["ward"],
        "city": shipping["city"],
        "discount_amount": discount_amount,
        "shipping_fee": shipping_fee,
        "total_price": total_price,
    })
    return dict(result.mappings().one())


async def add_order_detail(
    db: AsyncSession, *, order_key: UUID, variant_key: UUID, quantity: int,
    unit_price: int, cost_price: int, net_amount: int, product_promotion_key: UUID | None = None,
) -> None:
    db.add(models.OrderDetail(
        order_detail_order_key=order_key,
        order_detail_variant_key=variant_key,
        order_detail_quantity=quantity,
        order_detail_unit_price=unit_price,
        order_detail_cost_price=cost_price,
        order_detail_net_amount=net_amount,
        order_detail_product_promotion_key=product_promotion_key,
    ))
    await db.flush()


async def add_status_history(db, *, order_key, to_value, source, changed_by, from_value=None):
    await db.exec(text('''
        INSERT INTO ordering.order_status_history (
            order_status_history_order_key, order_status_history_from_value,
            order_status_history_to_value, order_status_history_source,
            order_status_history_changed_by_key
        ) VALUES (:order_key, :from_value, :to_value, :source, :changed_by)
    '''), params={
        "order_key": order_key,
        "from_value": from_value,
        "to_value": to_value,
        "source": source,
        "changed_by": changed_by,
    })


async def list_orders_for_account(
    db, account_key, *, status: str | None = None, statuses=None, limit: int = 50, offset: int = 0
):
    params: dict[str, Any] = {"account_key": account_key, "limit": limit, "offset": offset}
    status_clause = ""
    if statuses:
        placeholders = []
        for idx, value in enumerate(statuses):
            key = f"status_{idx}"
            placeholders.append(f":{key}")
            params[key] = value
        status_clause = f"AND order_status IN ({', '.join(placeholders)})"
    elif status:
        status_clause = "AND order_status = :status"
        params["status"] = status
    result = await db.exec(text(f'''
        SELECT order_code, order_status, order_payment_status, order_total_price,
               order_created_date, order_shipping_fee, order_discount_amount
        FROM ordering."order"
        WHERE order_account_key = :account_key {status_clause}
        ORDER BY order_created_date DESC
        LIMIT :limit OFFSET :offset
    '''), params=params)
    return [dict(row) for row in result.mappings().all()]


async def order_line_summaries_for_account(db, account_key) -> dict[str, list[tuple[Any, int]]]:
    """Map order_code -> [(variant_key, quantity), ...] for list UI."""
    result = await db.exec(text('''
        SELECT o.order_code, d.order_detail_variant_key, d.order_detail_quantity
        FROM ordering."order" o
        JOIN ordering.order_detail d ON d.order_detail_order_key = o.order_key
        WHERE o.order_account_key = :account_key
        ORDER BY o.order_created_date DESC, d.order_detail_key
    '''), params={"account_key": account_key})
    grouped: dict[str, list[tuple[Any, int]]] = {}
    for row in result.mappings().all():
        grouped.setdefault(row["order_code"], []).append(
            (row["order_detail_variant_key"], int(row["order_detail_quantity"]))
        )
    return grouped


async def count_orders_for_account(db, account_key) -> dict[str, int]:
    result = await db.exec(text('''
        SELECT order_status, COUNT(*) AS cnt
        FROM ordering."order"
        WHERE order_account_key = :account_key
        GROUP BY order_status
    '''), params={"account_key": account_key})
    return {row.order_status: int(row.cnt) for row in result}


async def get_order_for_account(db, account_key, order_code: str):
    result = await db.exec(text('''
        SELECT o.order_key, o.order_code, o.order_status, o.order_payment_status,
               o.order_total_price, o.order_shipping_fee, o.order_discount_amount,
               o.order_created_date, o.order_customer_name, o.order_customer_phone_number,
               o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
               p.payment_name
        FROM ordering."order" o
        JOIN ordering.payment p ON p.payment_key = o.order_payment_key
        WHERE o.order_account_key = :account_key AND o.order_code = :order_code
    '''), params={"account_key": account_key, "order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


async def list_order_details(db, order_key):
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_product_promotion_key
        FROM ordering.order_detail
        WHERE order_detail_order_key = :order_key
        ORDER BY order_detail_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def list_status_history(db, order_key):
    result = await db.exec(text('''
        SELECT order_status_history_from_value, order_status_history_to_value,
               order_status_history_source, order_status_history_changed_time
        FROM ordering.order_status_history
        WHERE order_status_history_order_key = :order_key
        ORDER BY order_status_history_changed_time, order_status_history_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]
