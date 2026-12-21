"""Truy vấn bảng đơn của schema ordering: order, order_detail, order_status_history, payment.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Uuid, any_, bindparam, func, literal, or_, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering import models
from app.modules.ordering.repository._search import _fold_col, _ilike_pattern, _phone_digits_pattern


async def read_a_order_for_update(db, code: str, *, account_key: UUID | None = None) -> models.Order | None:
    statement = select(models.Order).where(models.Order.order_code == code)
    if account_key is not None:
        statement = statement.where(models.Order.order_account_key == account_key)
    return (await db.exec(statement.with_for_update())).one_or_none()


async def read_order_details_for_stock(db, order_key: UUID) -> list[tuple[UUID, int]]:
    statement = (
        select(models.OrderDetail.order_detail_variant_key, models.OrderDetail.order_detail_quantity)
        .where(models.OrderDetail.order_detail_order_key == order_key)
        .order_by(models.OrderDetail.order_detail_variant_key)
    )
    return [(variant_key, quantity) for variant_key, quantity in (await db.exec(statement)).all()]


def create_a_order_status_history_for_cancellation(db, *, order_key: UUID, old_status: str, actor_key: UUID, source: str, reason: str | None) -> None:
    db.add(models.OrderStatusHistory(
        order_status_history_order_key=order_key,
        order_status_history_from_value=old_status,
        order_status_history_to_value="CANCELLED",
        order_status_history_source=source,
        order_status_history_changed_by_key=actor_key,
        order_status_history_note=reason,
    ))


async def read_a_order_for_shipping_update(db, order_code: str):
    o, payment = models.Order, models.Payment
    query = (
        select(
            o.order_key, o.order_code, o.order_status, o.order_payment_status,
            o.order_shipping_fee, o.order_total_price, o.order_discount_amount,
            o.order_customer_name, o.order_customer_phone_number,
            o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
            o.order_account_key, o.order_payment_key, payment.payment_name,
        )
        .join(payment, payment.payment_key == o.order_payment_key)
        .where(o.order_code == order_code)
        .with_for_update(of=o)
    )
    row = (await db.exec(query)).mappings().one_or_none()
    return dict(row) if row else None


async def update_a_order_shipping_status(db, order_key, old_status: str, new_status: str) -> None:
    o = models.Order
    await db.exec(
        update(o.__table__)
        .where(o.order_key == order_key, o.order_status == old_status)
        .values(order_status=new_status, order_updated_date=func.now())
    )
    await db.exec(
        insert(models.OrderStatusHistory).inline().values(
            order_status_history_order_key=order_key,
            order_status_history_from_value=old_status,
            order_status_history_to_value=new_status,
            order_status_history_source="SHIPPING_SIMULATOR",
        )
    )


def _order_details_query(order_key):
    d = models.OrderDetail
    return select(
        d.order_detail_variant_key, d.order_detail_quantity, d.order_detail_unit_price,
        d.order_detail_net_amount, d.order_detail_product_promotion_key,
    ).where(d.order_detail_order_key == order_key)


async def read_order_details_for_delivery(db, order_key) -> list[dict[str, Any]]:
    return [dict(row) for row in (await db.exec(_order_details_query(order_key))).mappings()]


async def read_order_details_for_promotion_refund(db, order_key) -> list[tuple[UUID, int, int]]:
    if not hasattr(db, "exec"):
        return []
    d = models.OrderDetail
    rows = (
        await db.exec(
            select(
                d.order_detail_product_promotion_key,
                d.order_detail_unit_price,
                d.order_detail_quantity,
            ).where(
                d.order_detail_order_key == order_key,
                d.order_detail_product_promotion_key.is_not(None),
            )
        )
    ).all()
    return [
        (promo_key, int(unit_price), int(qty))
        for promo_key, unit_price, qty in rows
        if promo_key is not None
    ]


async def update_a_order_cod_paid(db, order_key: UUID) -> None:
    order = models.Order
    payment = models.Payment
    cod_payment = select(payment.payment_key).where(payment.payment_name == "COD").scalar_subquery()
    await db.exec(
        update(order).where(order.order_key == order_key, order.order_payment_key == cod_payment)
        .values(order_payment_status="PAID")
    )


async def read_a_delivered_order(db, order_key: UUID) -> dict:
    order, payment = models.Order, models.Payment
    row, payment_name = (await db.exec(
        select(order, payment.payment_name)
        .join(payment, payment.payment_key == order.order_payment_key)
        .where(order.order_key == order_key, order.order_status == "DELIVERED")
    )).one()
    return row.model_dump() | {"payment_name": payment_name}


async def update_a_order_to_awaiting_pickup(db, order_code: str, employee_key) -> str | None:
    o = models.Order
    result = await db.exec(
        update(o.__table__)
        .where(o.order_code == order_code, o.order_status == "CONFIRMED")
        .values(order_status="AWAITING_PICKUP", order_updated_date=func.now())
        .returning(o.order_key)
    )
    order_key = result.scalar_one_or_none()
    if order_key is None:
        return None
    await db.exec(
        insert(models.OrderStatusHistory).inline().values(
            order_status_history_order_key=order_key,
            order_status_history_from_value="CONFIRMED",
            order_status_history_to_value="AWAITING_PICKUP",
            order_status_history_source="EMPLOYEE",
            order_status_history_changed_by_key=employee_key,
        )
    )
    return str(order_key)


async def read_a_order_status_by_code(db, order_code: str) -> str | None:
    query = select(models.Order.order_status).where(models.Order.order_code == order_code)
    return (await db.exec(query)).first()


async def read_a_payment_key_by_name(db, payment_name: str):
    query = select(models.Payment.payment_key).where(models.Payment.payment_name == payment_name)
    payment_key = (await db.exec(query)).first()
    if payment_key is None:
        raise LookupError(f"Không tìm thấy phương thức thanh toán {payment_name}")
    return payment_key


async def read_a_order_code_exists(db, order_code: str) -> bool:
    query = select(literal(1)).where(models.Order.order_code == order_code)
    return (await db.exec(query)).first() is not None


async def create_a_order(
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
    o = models.Order
    result = await db.exec(
        insert(o).values(
            order_code=order_code,
            order_account_key=account_key,
            order_payment_key=payment_key,
            order_order_promotion_key=order_promotion_key,
            order_code_promotion_key=code_promotion_key,
            order_customer_name=shipping["name"],
            order_customer_phone_number=shipping["phone"],
            order_customer_house_number=shipping["house_number"],
            order_customer_ward=shipping["ward"],
            order_customer_city=shipping["city"],
            order_discount_amount=discount_amount,
            order_shipping_fee=shipping_fee,
            order_total_price=total_price,
            order_payment_status="UNPAID",
            order_status="PENDING",
        ).returning(o.order_key, o.order_code, o.order_status, o.order_total_price, o.order_created_date)
    )
    return dict(result.mappings().one())


async def create_a_order_detail(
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


async def create_a_order_status_history(
    db, *, order_key, to_value, source, changed_by, from_value=None, note=None,
):
    db.add(models.OrderStatusHistory(
        order_status_history_order_key=order_key,
        order_status_history_from_value=from_value,
        order_status_history_to_value=to_value,
        order_status_history_source=source,
        order_status_history_changed_by_key=changed_by,
        order_status_history_note=note,
    ))
    await db.flush()


def _customer_order_filters(
    account_key, *, q: str, matching_variant_keys: list[UUID], created_since: datetime | None,
):
    order, detail = models.Order, models.OrderDetail
    filters = [order.order_account_key == account_key]
    if created_since is not None:
        filters.append(order.order_created_date >= created_since)
    if q:
        match = order.order_code.icontains(q, autoescape=True)
        if matching_variant_keys:
            keys = bindparam("matching_variant_keys", matching_variant_keys, type_=ARRAY(Uuid))
            matching_detail = (
                select(detail.order_detail_key)
                .where(
                    detail.order_detail_order_key == order.order_key,
                    detail.order_detail_variant_key == any_(keys),
                )
                .correlate(order)
                .exists()
            )
            match = match | matching_detail
        filters.append(match)
    return filters


async def read_orders_for_account(
    db, account_key, *, statuses=None, limit: int, offset: int,
    q: str, matching_variant_keys: list[UUID], created_since: datetime | None,
):
    order, payment = models.Order, models.Payment
    query = (
        select(
            order.order_code, order.order_status, order.order_payment_status, order.order_total_price,
            order.order_created_date, order.order_shipping_fee, order.order_discount_amount, payment.payment_name,
        )
        .join(payment, payment.payment_key == order.order_payment_key)
        .where(*_customer_order_filters(
            account_key, q=q, matching_variant_keys=matching_variant_keys, created_since=created_since,
        ))
        .order_by(order.order_created_date.desc(), order.order_code)
        .limit(limit)
        .offset(offset)
    )
    if statuses:
        query = query.where(order.order_status.in_(statuses))
    return [dict(row) for row in (await db.exec(query)).mappings()]


async def read_order_details_for_account(db, account_key, order_codes) -> dict[str, list[tuple[Any, int]]]:
    """Map order_code -> [(variant_key, quantity), ...] for list UI."""
    if not order_codes:
        return {}
    order, detail = models.Order, models.OrderDetail
    query = (
        select(order.order_code, detail.order_detail_variant_key, detail.order_detail_quantity)
        .join(detail, detail.order_detail_order_key == order.order_key)
        .where(order.order_account_key == account_key, order.order_code.in_(order_codes))
        .order_by(detail.order_detail_key)
    )
    grouped: dict[str, list[tuple[Any, int]]] = {}
    for code, variant_key, quantity in await db.exec(query):
        grouped.setdefault(code, []).append((variant_key, quantity))
    return grouped


async def read_order_counts_for_account(
    db, account_key, *, q: str, matching_variant_keys: list[UUID], created_since: datetime | None,
) -> dict[str, int]:
    order = models.Order
    query = (
        select(order.order_status, func.count())
        .where(*_customer_order_filters(
            account_key, q=q, matching_variant_keys=matching_variant_keys, created_since=created_since,
        ))
        .group_by(order.order_status)
    )
    return dict((await db.exec(query)).all())


async def read_a_order_for_account(db, account_key, order_code: str):
    o, payment = models.Order, models.Payment
    query = (
        select(
            o.order_key, o.order_code, o.order_status, o.order_payment_status,
            o.order_total_price, o.order_shipping_fee, o.order_discount_amount,
            o.order_created_date, o.order_customer_name, o.order_customer_phone_number,
            o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
            payment.payment_name,
        )
        .join(payment, payment.payment_key == o.order_payment_key)
        .where(o.order_account_key == account_key, o.order_code == order_code)
    )
    row = (await db.exec(query)).mappings().one_or_none()
    return dict(row) if row else None


async def read_order_details(db, order_key):
    query = _order_details_query(order_key).order_by(models.OrderDetail.order_detail_key)
    return [dict(row) for row in (await db.exec(query)).mappings()]


async def read_order_status_histories(db, order_key):
    h = models.OrderStatusHistory
    query = (
        select(
            h.order_status_history_from_value, h.order_status_history_to_value,
            h.order_status_history_source, h.order_status_history_note,
            h.order_status_history_changed_by_key, h.order_status_history_changed_time,
        )
        .where(h.order_status_history_order_key == order_key)
        .order_by(h.order_status_history_changed_time, h.order_status_history_key)
    )
    return [dict(row) for row in (await db.exec(query)).mappings()]


def _staff_filters(
    *, status: str | None, created_from, created_to, q: str | None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
) -> list[Any]:
    o, payment = models.Order, models.Payment
    filters: list[Any] = []
    if status:
        filters.append(o.order_status == status)
    if payment_method:
        filters.append(payment.payment_name == payment_method)
    if payment_status:
        filters.append(o.order_payment_status == payment_status)
    if created_from is not None:
        filters.append(o.order_created_date >= created_from)
    if created_to is not None:
        filters.append(o.order_created_date < created_to)
    if amount_min is not None:
        filters.append(o.order_total_price >= amount_min)
    if amount_max is not None:
        if amount_max_exclusive:
            filters.append(o.order_total_price < amount_max)
        else:
            filters.append(o.order_total_price <= amount_max)
    pattern = _ilike_pattern(q)
    phone_pattern = _phone_digits_pattern(q)
    if pattern:
        search_parts = [
            _fold_col(o.order_code).ilike(pattern, escape="\\"),
            _fold_col(o.order_customer_name).ilike(pattern, escape="\\"),
            _fold_col(o.order_customer_phone_number).ilike(pattern, escape="\\"),
        ]
        if phone_pattern:
            phone_digits = func.regexp_replace(
                o.order_customer_phone_number, "[^0-9]", "", "g",
            )
            search_parts.append(phone_digits.ilike(phone_pattern, escape="\\"))
        filters.append(or_(*search_parts))
    return filters


def _staff_orders_join():
    o, payment = models.Order, models.Payment
    return o, payment, payment.payment_key == o.order_payment_key


async def read_a_staff_order_count(
    db, *, status: str | None = None, created_from=None, created_to=None, q: str | None = None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
) -> int:
    o, payment, join_on = _staff_orders_join()
    filters = _staff_filters(
        status=status, created_from=created_from, created_to=created_to, q=q,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
        payment_method=payment_method, payment_status=payment_status,
    )
    statement = (
        select(func.count())
        .select_from(o)
        .join(payment, join_on)
        .where(*filters)
    )
    return int((await db.exec(statement)).first() or 0)


async def read_staff_orders(
    db, *, status: str | None = None, created_from=None, created_to=None, q: str | None = None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
    limit: int = 20, offset: int = 0,
):
    o, payment, join_on = _staff_orders_join()
    filters = _staff_filters(
        status=status, created_from=created_from, created_to=created_to, q=q,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
        payment_method=payment_method, payment_status=payment_status,
    )
    statement = (
        select(
            o.order_code, o.order_status, o.order_payment_status, o.order_total_price,
            o.order_created_date, o.order_customer_name, o.order_customer_phone_number,
            payment.payment_name,
        )
        .join(payment, join_on)
        .where(*filters)
        .order_by(o.order_created_date.desc(), o.order_code.desc())
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in (await db.exec(statement)).mappings().all()]


async def read_a_staff_order_position(
    db, code: str, *, status: str | None = None, created_from=None, created_to=None,
    q: str | None = None, amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False, payment_method: str | None = None,
) -> int | None:
    """Vị trí (1-based) của đơn trong danh sách Nhân viên đã lọc, cùng thứ tự với read_staff_orders."""
    o, payment, join_on = _staff_orders_join()
    filters = _staff_filters(
        status=status, created_from=created_from, created_to=created_to, q=q,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive, payment_method=payment_method,
    )
    ranked = (
        select(
            o.order_code.label("order_code"),
            func.row_number().over(
                order_by=(o.order_created_date.desc(), o.order_code.desc()),
            ).label("position"),
        )
        .select_from(o)
        .join(payment, join_on)
        .where(*filters)
        .subquery()
    )
    statement = select(ranked.c.position).where(ranked.c.order_code == code)
    return (await db.exec(statement)).first()


async def read_a_order_by_code(db, order_code: str, *, for_update: bool = False):
    o, payment, join_on = _staff_orders_join()
    statement = (
        select(
            o.order_key, o.order_code, o.order_status, o.order_payment_status,
            o.order_shipping_fee, o.order_total_price, o.order_discount_amount,
            o.order_customer_name, o.order_customer_phone_number,
            o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
            o.order_account_key, o.order_order_promotion_key, o.order_code_promotion_key,
            o.order_created_date, payment.payment_name,
        )
        .join(payment, join_on)
        .where(o.order_code == order_code)
    )
    if for_update:
        statement = statement.with_for_update(of=o)
    row = (await db.exec(statement)).mappings().one_or_none()
    return dict(row) if row else None


async def update_a_order_to_confirmed(db, order_key) -> int:
    o = models.Order
    result = await db.exec(
        update(o)
        .where(o.order_key == order_key, o.order_status == "PENDING")
        .values(order_status="CONFIRMED", order_updated_date=func.now()),
    )
    return int(result.rowcount or 0)
