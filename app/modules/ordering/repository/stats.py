"""Truy vấn tổng hợp trên bảng đơn của ordering cho báo cáo (UC-37) và tồn kho.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import String, cast, func, literal
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering import models
from app.modules.ordering.schemas import SalesStats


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
            models.Order.order_account_key,
            (models.Order.order_total_price - models.Order.order_shipping_fee).label("revenue"),
        )
        .where(models.Order.order_status == "DELIVERED", delivered_in_period)
        .cte("delivered")
    )


async def read_sales_stats(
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


async def read_variant_revenues(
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


async def read_customer_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    """Tổng doanh thu đơn DELIVERED theo tài khoản khách hàng."""
    delivered = _delivered_orders_cte(starts_at, ends_before)
    statement = (
        select(
            delivered.c.order_account_key,
            func.sum(delivered.c.revenue),
        )
        .group_by(delivered.c.order_account_key)
    )
    result = await db.exec(statement)
    return {account_key: int(amount) for account_key, amount in result}


async def read_staff_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID | None, int]:
    """Tổng doanh thu đơn DELIVERED theo nhân viên thao tác gần nhất trong lịch sử đơn."""
    delivered = _delivered_orders_cte(starts_at, ends_before)
    latest_employee = (
        select(models.OrderStatusHistory.order_status_history_changed_by_key)
        .where(
            models.OrderStatusHistory.order_status_history_order_key == delivered.c.order_key,
            models.OrderStatusHistory.order_status_history_source == "EMPLOYEE",
            models.OrderStatusHistory.order_status_history_changed_by_key.is_not(None),
        )
        .order_by(models.OrderStatusHistory.order_status_history_changed_time.desc())
        .limit(1)
        .correlate(delivered)
        .scalar_subquery()
    )
    attributed = select(
        latest_employee.label("staff_key"),
        delivered.c.revenue.label("revenue"),
    ).cte("attributed_staff_orders")
    statement = (
        select(attributed.c.staff_key, func.sum(attributed.c.revenue))
        .group_by(attributed.c.staff_key)
    )
    result = await db.exec(statement)
    return {staff_key: int(amount) for staff_key, amount in result}


async def read_delivered_variant_sales(db: AsyncSession, since: datetime):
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
