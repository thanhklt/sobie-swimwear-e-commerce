"""Truy vấn bảng đơn của schema ordering: order, order_detail, order_status_history, payment.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Uuid, any_, bindparam, func, or_, text, update
from sqlalchemy.dialects.postgresql import ARRAY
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


async def read_orders_for_shipping(db) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_code, order_status
        FROM ordering."order"
        WHERE order_status IN ('AWAITING_PICKUP', 'SHIPPING', 'DELIVERY_FAILED')
        ORDER BY order_created_date
    '''))
    return [dict(row) for row in result.mappings().all()]


async def read_a_order_for_shipping_update(db, order_code: str):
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


async def update_a_order_shipping_status(db, order_key, old_status: str, new_status: str) -> None:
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


async def read_order_details_for_delivery(db, order_key) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_net_amount, order_detail_product_promotion_key
        FROM ordering.order_detail WHERE order_detail_order_key = :order_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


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


async def read_a_order_status_by_code(db, order_code: str) -> str | None:
    result = await db.exec(text('''
        SELECT order_status FROM ordering."order" WHERE order_code = :order_code
    '''), params={"order_code": order_code})
    row = result.first()
    return row[0] if row else None


async def read_a_payment_key_by_name(db, payment_name: str):
    result = await db.exec(text('''
        SELECT payment_key FROM ordering.payment WHERE payment_name = :name
    '''), params={"name": payment_name})
    row = result.first()
    if row is None:
        raise LookupError(f"Không tìm thấy phương thức thanh toán {payment_name}")
    return row[0]


async def read_a_order_code_exists(db, order_code: str) -> bool:
    result = await db.exec(text('''
        SELECT 1 FROM ordering."order" WHERE order_code = :code
    '''), params={"code": order_code})
    return result.first() is not None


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


async def read_order_details(db, order_key):
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_net_amount, order_detail_product_promotion_key
        FROM ordering.order_detail
        WHERE order_detail_order_key = :order_key
        ORDER BY order_detail_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def read_order_status_histories(db, order_key):
    result = await db.exec(text('''
        SELECT order_status_history_from_value, order_status_history_to_value,
               order_status_history_source, order_status_history_note,
               order_status_history_changed_by_key, order_status_history_changed_time
        FROM ordering.order_status_history
        WHERE order_status_history_order_key = :order_key
        ORDER BY order_status_history_changed_time, order_status_history_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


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
