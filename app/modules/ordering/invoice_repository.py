"""Truy vấn ORM hóa đơn UC-27."""

from uuid import UUID

from sqlalchemy import func, or_
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering import models


def _delivered_invoice_id(order_code: str):
    return (
        select(models.Invoice.invoice_id)
        .join(models.Order, models.Order.order_key == models.Invoice.invoice_order_key)
        .where(models.Order.order_code == order_code, models.Order.order_status == "DELIVERED")
    )


async def customer_invoice_id(db: AsyncSession, account_key: UUID, order_code: str) -> str | None:
    query = _delivered_invoice_id(order_code).where(models.Order.order_account_key == account_key)
    return (await db.exec(query)).one_or_none()


async def staff_invoice_id(db: AsyncSession, order_code: str) -> str | None:
    return (await db.exec(_delivered_invoice_id(order_code))).one_or_none()


async def customer_invoice_for_order(db: AsyncSession, account_key: UUID, order_code: str):
    query = (
        select(models.Order.order_status, models.Invoice)
        .select_from(models.Order)
        .outerjoin(models.Invoice, models.Invoice.invoice_order_key == models.Order.order_key)
        .where(models.Order.order_account_key == account_key, models.Order.order_code == order_code)
    )
    return (await db.exec(query)).one_or_none()


async def staff_invoice_by_id(db: AsyncSession, invoice_id: str):
    query = (
        select(models.Invoice, models.Order.order_code)
        .join(models.Order, models.Order.order_key == models.Invoice.invoice_order_key)
        .where(models.Invoice.invoice_id == invoice_id)
    )
    return (await db.exec(query)).one_or_none()


async def list_staff_invoices(db: AsyncSession, *, search: str, page: int, page_size: int):
    query = (
        select(models.Invoice.invoice_id, models.Order.order_code, models.Invoice.invoice_created_date)
        .join(models.Order, models.Order.order_key == models.Invoice.invoice_order_key)
    )
    if search:
        query = query.where(or_(
            models.Invoice.invoice_id.contains(search, autoescape=True),
            models.Order.order_code.contains(search, autoescape=True),
        ))
    count = (await db.exec(select(func.count()).select_from(query.subquery()))).one()
    last_page = max(1, (count + page_size - 1) // page_size)
    current_page = min(page, last_page)
    query = query.order_by(
        models.Invoice.invoice_created_date.desc(), models.Invoice.invoice_id.desc(),
    ).offset((current_page - 1) * page_size).limit(page_size)
    return (await db.exec(query)).all(), current_page, last_page
