"""Truy vấn bảng inventory.supplier."""

from uuid import UUID

from sqlalchemy import Sequence, delete, func, update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.inventory import models
from app.modules.inventory.repository._codes import _allocate_code


_SUPPLIER_NUMBER = Sequence("supplier_number_seq", schema="inventory")


def _normalized_supplier_name():
    return func.lower(func.btrim(models.Supplier.supplier_name))


async def read_suppliers(
    db: AsyncSession, *, q: str = "", offset: int = 0, limit: int | None = 20,
) -> tuple[list[dict], int]:
    supplier = models.Supplier
    rows = select(supplier)
    count = select(func.count()).select_from(supplier)
    if term := q.strip():
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        condition = _normalized_supplier_name().like(func.lower(f"%{escaped}%"), escape="\\")
        rows = rows.where(condition)
        count = count.where(condition)
    total = (await db.exec(count)).one()
    rows = rows.order_by(supplier.supplier_name, supplier.supplier_id).offset(offset).limit(limit)
    return [row.model_dump() for row in await db.exec(rows)], total


async def _supplier_by_key(db: AsyncSession, supplier_key: UUID, *, lock: bool = False):
    query = select(models.Supplier).where(models.Supplier.supplier_key == supplier_key)
    if lock:
        query = query.with_for_update()
    return (await db.exec(query)).one_or_none()


async def read_a_supplier(db: AsyncSession, supplier_key: UUID) -> dict | None:
    supplier = await _supplier_by_key(db, supplier_key)
    return supplier.model_dump() if supplier is not None else None


async def read_a_supplier_for_update(db: AsyncSession, supplier_key: UUID) -> dict | None:
    supplier = await _supplier_by_key(db, supplier_key, lock=True)
    return supplier.model_dump() if supplier is not None else None


async def read_suppliers_active(db: AsyncSession) -> list[dict]:
    supplier = models.Supplier
    query = select(supplier).where(supplier.supplier_status == "ACTIVE")
    query = query.order_by(supplier.supplier_name, supplier.supplier_id)
    return [row.model_dump() for row in await db.exec(query)]


def _supplier_fields(name: str, phone_number: str, email: str, address: str) -> dict:
    return {
        "supplier_name": name.strip(),
        "supplier_phone_number": phone_number.strip(),
        "supplier_email": email.strip() or None,
        "supplier_address": address.strip() or None,
    }


async def create_a_supplier(db: AsyncSession, *, name: str, phone_number: str, email: str, address: str) -> dict:
    supplier_id = await _allocate_code(db, _SUPPLIER_NUMBER, "NCC", "supplier_code_exhausted")
    supplier = models.Supplier(supplier_id=supplier_id, **_supplier_fields(name, phone_number, email, address))
    db.add(supplier)
    await db.flush()
    return supplier.model_dump()


async def update_a_supplier(
    db: AsyncSession, supplier_key: UUID, *, name: str, phone_number: str, email: str, address: str,
) -> dict:
    supplier = await _supplier_by_key(db, supplier_key)
    if supplier is None:
        raise ValueError("supplier_not_found")
    supplier.sqlmodel_update(_supplier_fields(name, phone_number, email, address))
    await db.flush()
    return supplier.model_dump()


async def update_a_supplier_to_inactive(db: AsyncSession, supplier_key: UUID) -> None:
    supplier = models.Supplier
    await db.exec(update(supplier).where(supplier.supplier_key == supplier_key).values(supplier_status="INACTIVE"))


async def delete_a_supplier(db: AsyncSession, supplier_key: UUID) -> None:
    supplier = models.Supplier
    await db.exec(delete(supplier).where(supplier.supplier_key == supplier_key))
