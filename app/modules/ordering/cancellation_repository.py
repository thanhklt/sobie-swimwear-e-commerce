"""Truy vấn đơn và ghi nhận lịch sử hủy đơn cho UC-22."""

from uuid import UUID

from sqlmodel import select

from app.modules.ordering import models


async def lock_order(db, code: str, *, account_key: UUID | None = None) -> models.Order | None:
    statement = select(models.Order).where(models.Order.order_code == code)
    if account_key is not None:
        statement = statement.where(models.Order.order_account_key == account_key)
    return (await db.exec(statement.with_for_update())).one_or_none()


async def order_stock_lines(db, order_key: UUID) -> list[tuple[UUID, int]]:
    statement = (
        select(models.OrderDetail.order_detail_variant_key, models.OrderDetail.order_detail_quantity)
        .where(models.OrderDetail.order_detail_order_key == order_key)
        .order_by(models.OrderDetail.order_detail_variant_key)
    )
    return [(variant_key, quantity) for variant_key, quantity in (await db.exec(statement)).all()]


def record_cancellation(db, *, order_key: UUID, old_status: str, actor_key: UUID, source: str, reason: str | None) -> None:
    db.add(models.OrderStatusHistory(
        order_status_history_order_key=order_key,
        order_status_history_from_value=old_status,
        order_status_history_to_value="CANCELLED",
        order_status_history_source=source,
        order_status_history_changed_by_key=actor_key,
        order_status_history_note=reason,
    ))
