"""Truy vấn bảng hóa đơn của schema ordering: invoice, invoice_job.

Không truy vấn bảng của module khác.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Numeric, cast, func, or_
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering import models
from app.modules.ordering.repository._search import _fold_col, _ilike_pattern


async def create_a_invoice_job(db, order_key: UUID) -> None:
    db.add(models.InvoiceJob(invoice_job_order_key=order_key))


async def read_a_invoice_job_for_update(db, *, order_key: UUID | None = None) -> models.InvoiceJob | None:
    job = models.InvoiceJob
    statement = select(job).where(job.invoice_job_retry_at <= func.now())
    if order_key is not None:
        statement = statement.where(job.invoice_job_order_key == order_key)
    return (await db.exec(
        statement.order_by(job.invoice_job_retry_at, job.invoice_job_order_key)
        .limit(1).with_for_update(skip_locked=True)
    )).one_or_none()


async def update_a_invoice_job_retry_at(db, job: models.InvoiceJob, retry_at: datetime) -> None:
    job.invoice_job_retry_at = retry_at


async def delete_a_invoice_job(db, job: models.InvoiceJob) -> None:
    await db.delete(job)


async def read_a_invoice_exists_for_order(db, order_key: UUID) -> bool:
    invoice = models.Invoice
    return (await db.exec(
        select(invoice.invoice_order_key).where(invoice.invoice_order_key == order_key)
    )).one_or_none() is not None


async def create_a_invoice(db, order: dict[str, Any], snapshot: dict[str, Any]) -> None:
    invoice = models.Invoice
    await db.exec(
        insert(invoice).values(
            invoice_id=f"HD-{order['order_code']}",
            invoice_order_key=order["order_key"],
            invoice_snapshot_json=snapshot,
        ).on_conflict_do_nothing(index_elements=[invoice.invoice_order_key])
    )


async def read_a_invoice_by_order_code(db, order_code: str):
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


async def read_a_staff_invoice_count(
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


async def read_staff_invoices(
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


async def read_a_staff_invoice_position(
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


def _delivered_invoice_id(order_code: str):
    return (
        select(models.Invoice.invoice_id)
        .join(models.Order, models.Order.order_key == models.Invoice.invoice_order_key)
        .where(models.Order.order_code == order_code, models.Order.order_status == "DELIVERED")
    )


async def read_a_invoice_id_for_customer(db: AsyncSession, account_key: UUID, order_code: str) -> str | None:
    query = _delivered_invoice_id(order_code).where(models.Order.order_account_key == account_key)
    return (await db.exec(query)).one_or_none()


async def read_a_invoice_for_customer(db: AsyncSession, account_key: UUID, order_code: str):
    query = (
        select(models.Order.order_status, models.Invoice)
        .select_from(models.Order)
        .outerjoin(models.Invoice, models.Invoice.invoice_order_key == models.Order.order_key)
        .where(models.Order.order_account_key == account_key, models.Order.order_code == order_code)
    )
    return (await db.exec(query)).one_or_none()


async def read_a_invoice_by_id(db: AsyncSession, invoice_id: str):
    query = (
        select(models.Invoice, models.Order.order_code)
        .join(models.Order, models.Order.order_key == models.Invoice.invoice_order_key)
        .where(models.Invoice.invoice_id == invoice_id)
    )
    return (await db.exec(query)).one_or_none()
