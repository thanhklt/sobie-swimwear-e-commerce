"""Truy vấn các bảng thuộc schema ordering.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Numeric, String, Uuid, any_, bindparam, cast, func, literal, or_, text, update
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, insert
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


async def get_customer_revenues(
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


async def get_staff_revenues(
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
        WHERE order_status IN ('AWAITING_PICKUP', 'SHIPPING', 'DELIVERY_FAILED')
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
               order_detail_net_amount, order_detail_product_promotion_key
        FROM ordering.order_detail WHERE order_detail_order_key = :order_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def mark_delivered_cod_paid(db, order_key: UUID) -> None:
    order = models.Order
    payment = models.Payment
    cod_payment = select(payment.payment_key).where(payment.payment_name == "COD").scalar_subquery()
    await db.exec(
        update(order).where(order.order_key == order_key, order.order_payment_key == cod_payment)
        .values(order_payment_status="PAID")
    )


async def enqueue_invoice(db, order_key: UUID) -> None:
    db.add(models.InvoiceJob(invoice_job_order_key=order_key))


async def claim_invoice(db, *, order_key: UUID | None = None) -> models.InvoiceJob | None:
    job = models.InvoiceJob
    statement = select(job).where(job.invoice_job_retry_at <= func.now())
    if order_key is not None:
        statement = statement.where(job.invoice_job_order_key == order_key)
    return (await db.exec(
        statement.order_by(job.invoice_job_retry_at, job.invoice_job_order_key)
        .limit(1).with_for_update(skip_locked=True)
    )).one_or_none()


async def reschedule_invoice_job(db, job: models.InvoiceJob, retry_at: datetime) -> None:
    job.invoice_job_retry_at = retry_at


async def delete_invoice_job(db, job: models.InvoiceJob) -> None:
    await db.delete(job)


async def invoice_exists_for_order(db, order_key: UUID) -> bool:
    invoice = models.Invoice
    return (await db.exec(
        select(invoice.invoice_order_key).where(invoice.invoice_order_key == order_key)
    )).one_or_none() is not None


async def get_delivered_order_for_invoice(db, order_key: UUID) -> dict:
    order, payment = models.Order, models.Payment
    row, payment_name = (await db.exec(
        select(order, payment.payment_name)
        .join(payment, payment.payment_key == order.order_payment_key)
        .where(order.order_key == order_key, order.order_status == "DELIVERED")
    )).one()
    return row.model_dump() | {"payment_name": payment_name}


async def create_delivery_invoice(db, order: dict[str, Any], snapshot: dict[str, Any]) -> None:
    invoice = models.Invoice
    await db.exec(
        insert(invoice).values(
            invoice_id=f"HD-{order['order_code']}",
            invoice_order_key=order["order_key"],
            invoice_snapshot_json=snapshot,
        ).on_conflict_do_nothing(index_elements=[invoice.invoice_order_key])
    )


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


async def add_status_history(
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


async def list_orders_for_account(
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


async def order_line_summaries_for_account(db, account_key, order_codes) -> dict[str, list[tuple[Any, int]]]:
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


async def count_orders_for_account(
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
               order_detail_net_amount, order_detail_product_promotion_key
        FROM ordering.order_detail
        WHERE order_detail_order_key = :order_key
        ORDER BY order_detail_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def list_status_history(db, order_key):
    result = await db.exec(text('''
        SELECT order_status_history_from_value, order_status_history_to_value,
               order_status_history_source, order_status_history_note,
               order_status_history_changed_by_key, order_status_history_changed_time
        FROM ordering.order_status_history
        WHERE order_status_history_order_key = :order_key
        ORDER BY order_status_history_changed_time, order_status_history_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


# Bỏ dấu tiếng Việt (UC-23 AC-16); không dùng extension unaccent để chạy được trên volume cũ.
_VI_ACCENTS = "áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ"
_VI_PLAIN = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"


def _fold_col(column):
    return func.translate(func.lower(column), literal(_VI_ACCENTS), literal(_VI_PLAIN))


def _fold_vi(value: str) -> str:
    """Chuẩn hóa tìm kiếm: lower + bỏ dấu (Thùy và Thuỳ cùng thành thuy)."""
    return value.casefold().translate(str.maketrans(_VI_ACCENTS, _VI_PLAIN))


def _ilike_pattern(raw: str | None) -> str | None:
    """Trim, bỏ # ở đầu, bỏ dấu tiếng Việt, partial match. Giới hạn 100 ký tự [GD]."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    keyword = keyword[:100]
    if not keyword:
        return None
    folded = _fold_vi(keyword)
    escaped = folded.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _phone_digits_pattern(raw: str | None) -> str | None:
    """Khi từ khóa chủ yếu là số điện thoại: bỏ khoảng trắng/gạch để khớp SĐT lưu dạng liền."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    digits = "".join(ch for ch in keyword if ch.isdigit())
    if len(digits) < 3:
        return None
    non_digit = "".join(ch for ch in keyword if not ch.isdigit() and not ch.isspace() and ch not in "-.()/+")
    if non_digit:
        return None
    digits = digits[:100]
    escaped = digits.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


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


async def count_staff_orders(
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


async def list_staff_orders(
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


async def locate_staff_order(
    db, code: str, *, status: str | None = None, created_from=None, created_to=None,
    q: str | None = None, amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False, payment_method: str | None = None,
) -> int | None:
    """Vị trí (1-based) của đơn trong danh sách Nhân viên đã lọc, cùng thứ tự với list_staff_orders."""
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


async def get_order_by_code(db, order_code: str, *, for_update: bool = False):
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


async def confirm_order(db, order_key) -> int:
    o = models.Order
    result = await db.exec(
        update(o)
        .where(o.order_key == order_key, o.order_status == "PENDING")
        .values(order_status="CONFIRMED", order_updated_date=func.now()),
    )
    return int(result.rowcount or 0)


async def get_invoice_by_order_code(db, order_code: str):
    invoice, o = models.Invoice, models.Order
    statement = (
        select(
            invoice.invoice_id, invoice.invoice_created_date, invoice.invoice_snapshot_json,
            o.order_code,
        )
        .join(o, o.order_key == invoice.invoice_order_key)
        .where(o.order_code == order_code)
    )
    row = (await db.exec(statement)).mappings().one_or_none()
    return dict(row) if row else None


# UC-27 1a: tổng thanh toán đã lưu trong snapshot (total_payment; seed cũ total_price).
def _invoice_total_expr():
    snap = models.Invoice.invoice_snapshot_json
    numeric = Numeric(12, 0)
    return func.coalesce(
        cast(func.nullif(snap["total_payment"].astext, ""), numeric),
        cast(func.nullif(snap["total_price"].astext, ""), numeric),
        0,
    )


def _staff_invoice_join():
    invoice, o, payment = models.Invoice, models.Order, models.Payment
    return invoice, o, payment, (
        o.order_key == invoice.invoice_order_key,
        payment.payment_key == o.order_payment_key,
    )


def _staff_invoice_filters(
    *,
    q: str | None = None,
    payment: str | None = None,
    issued_from=None,
    issued_to=None,
    amount_min: int | None = None,
    amount_max: int | None = None,
    amount_max_exclusive: bool = False,
) -> list[Any]:
    invoice, o, payment_model, _ = _staff_invoice_join()
    filters: list[Any] = []
    if payment:
        filters.append(payment_model.payment_name == payment)
    if issued_from is not None:
        filters.append(invoice.invoice_created_date >= issued_from)
    if issued_to is not None:
        filters.append(invoice.invoice_created_date < issued_to)
    total = _invoice_total_expr()
    if amount_min is not None:
        filters.append(total >= amount_min)
    if amount_max is not None:
        if amount_max_exclusive:
            filters.append(total < amount_max)
        else:
            filters.append(total <= amount_max)
    pattern = _ilike_pattern(q)
    if pattern:
        filters.append(or_(
            _fold_col(invoice.invoice_id).ilike(pattern, escape="\\"),
            _fold_col(o.order_code).ilike(pattern, escape="\\"),
            _fold_col(o.order_customer_name).ilike(pattern, escape="\\"),
            _fold_col(o.order_customer_phone_number).ilike(pattern, escape="\\"),
        ))
    return filters


def _staff_invoice_order_by(sort: str):
    invoice = models.Invoice
    total = _invoice_total_expr()
    options = {
        "issued_desc": (invoice.invoice_created_date.desc(), invoice.invoice_id.desc()),
        "issued_asc": (invoice.invoice_created_date.asc(), invoice.invoice_id.asc()),
        "total_asc": (total.asc().nulls_last(), invoice.invoice_created_date.desc(), invoice.invoice_id.desc()),
        "total_desc": (total.desc().nulls_last(), invoice.invoice_created_date.desc(), invoice.invoice_id.desc()),
    }
    return options.get(sort) or options["issued_desc"]


async def count_staff_invoices(
    db, *, q: str | None = None, payment: str | None = None,
    issued_from=None, issued_to=None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
) -> int:
    invoice, o, payment_model, (order_join, payment_join) = _staff_invoice_join()
    filters = _staff_invoice_filters(
        q=q, payment=payment, issued_from=issued_from, issued_to=issued_to,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
    )
    statement = (
        select(func.count())
        .select_from(invoice)
        .join(o, order_join)
        .join(payment_model, payment_join)
        .where(*filters)
    )
    return int((await db.exec(statement)).first() or 0)


async def list_staff_invoices(
    db, *, q: str | None = None, payment: str | None = None,
    issued_from=None, issued_to=None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    sort: str = "issued_desc",
    limit: int = 20, offset: int = 0,
):
    invoice, o, payment_model, (order_join, payment_join) = _staff_invoice_join()
    filters = _staff_invoice_filters(
        q=q, payment=payment, issued_from=issued_from, issued_to=issued_to,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
    )
    total_expr = _invoice_total_expr().label("invoice_total")
    statement = (
        select(
            invoice.invoice_id, invoice.invoice_created_date,
            o.order_code, o.order_customer_name, o.order_customer_phone_number,
            total_expr, payment_model.payment_name,
        )
        .join(o, order_join)
        .join(payment_model, payment_join)
        .where(*filters)
        .order_by(*_staff_invoice_order_by(sort))
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in (await db.exec(statement)).mappings().all()]


async def locate_staff_invoice(
    db, code: str, *, q: str | None = None, payment: str | None = None,
    issued_from=None, issued_to=None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    sort: str = "issued_desc",
):
    """Vị trí (1-based) của hóa đơn theo mã đơn hoặc mã hóa đơn trong danh sách đã lọc + sắp xếp."""
    invoice, o, payment_model, (order_join, payment_join) = _staff_invoice_join()
    filters = _staff_invoice_filters(
        q=q, payment=payment, issued_from=issued_from, issued_to=issued_to,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
    )
    ranked = (
        select(
            o.order_code.label("order_code"),
            invoice.invoice_id.label("invoice_id"),
            func.row_number().over(order_by=_staff_invoice_order_by(sort)).label("position"),
        )
        .select_from(invoice)
        .join(o, order_join)
        .join(payment_model, payment_join)
        .where(*filters)
        .subquery()
    )
    statement = select(ranked.c.order_code, ranked.c.position).where(
        or_(ranked.c.order_code == code, ranked.c.invoice_id == code),
    )
    row = (await db.exec(statement)).mappings().first()
    return dict(row) if row else None
