"""Truy vấn bảng inventory.goods_receipt và inventory.goods_receipt_detail."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Sequence, delete, func, update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.inventory import models
from app.modules.inventory.repository._codes import _allocate_code
from app.modules.inventory.schemas import PurchaseTotal


_RECEIPT_NUMBER = Sequence("goods_receipt_number_seq", schema="inventory")


async def read_a_goods_receipt_exists_for_supplier(db: AsyncSession, supplier_key: UUID) -> bool:
    receipt = models.GoodsReceipt
    query = select(receipt.goods_receipt_key).where(receipt.goods_receipt_supplier_key == supplier_key)
    return (await db.exec(query.limit(1))).first() is not None


async def read_goods_receipts(
    db: AsyncSession, *, status: str | None = None, supplier_key: UUID | None = None,
    offset: int = 0, limit: int = 20,
) -> tuple[list[dict], int]:
    receipt = models.GoodsReceipt
    supplier = models.Supplier
    conditions = []
    if status is not None:
        conditions.append(receipt.goods_receipt_status == status)
    if supplier_key is not None:
        conditions.append(receipt.goods_receipt_supplier_key == supplier_key)
    total = (await db.exec(select(func.count()).select_from(receipt).where(*conditions))).one()
    query = (
        select(receipt, supplier.supplier_name)
        .join(supplier, supplier.supplier_key == receipt.goods_receipt_supplier_key)
        .where(*conditions)
        .order_by(receipt.goods_receipt_created_date.desc(), receipt.goods_receipt_id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [row.model_dump() | {"supplier_name": name} for row, name in await db.exec(query)], total


async def _read_receipt(db: AsyncSession, receipt_key: UUID, *, lock: bool = False) -> dict | None:
    receipt = models.GoodsReceipt
    query = select(receipt).where(receipt.goods_receipt_key == receipt_key)
    if lock:
        query = query.with_for_update()
    row = (await db.exec(query)).one_or_none()
    return row.model_dump() if row is not None else None


async def read_a_goods_receipt(db: AsyncSession, receipt_key: UUID) -> dict | None:
    return await _read_receipt(db, receipt_key)


async def read_a_goods_receipt_for_update(db: AsyncSession, receipt_key: UUID) -> dict | None:
    return await _read_receipt(db, receipt_key, lock=True)


async def read_goods_receipt_details(db: AsyncSession, receipt_key: UUID) -> list[dict]:
    line = models.GoodsReceiptDetail
    query = (
        select(line)
        .where(line.goods_receipt_detail_goods_receipt_key == receipt_key)
        .order_by(line.goods_receipt_detail_variant_key)
    )
    return [row.model_dump() for row in await db.exec(query)]


async def create_a_goods_receipt(
    db: AsyncSession, *, supplier_key: UUID, account_key: UUID, total: int,
) -> dict:
    receipt = models.GoodsReceipt(
        goods_receipt_id=await _allocate_code(db, _RECEIPT_NUMBER, "PN", "receipt_code_exhausted"),
        goods_receipt_final_price=Decimal(total),
        goods_receipt_supplier_key=supplier_key,
        goods_receipt_account_key=account_key,
    )
    db.add(receipt)
    await db.flush()
    return receipt.model_dump()


async def update_goods_receipt_details_for_receipt(db: AsyncSession, receipt_key: UUID, lines: list[dict]) -> None:
    detail = models.GoodsReceiptDetail
    await db.exec(delete(detail).where(detail.goods_receipt_detail_goods_receipt_key == receipt_key))
    db.add_all([
        detail(
            goods_receipt_detail_goods_receipt_key=receipt_key,
            goods_receipt_detail_variant_key=line["variant_key"],
            goods_receipt_detail_quantity=line["quantity"],
            goods_receipt_detail_unit_price=Decimal(line["unit_price"]),
            goods_receipt_detail_total_price=Decimal(line["total_price"]),
        )
        for line in lines
    ])


async def update_a_goods_receipt(db: AsyncSession, receipt_key: UUID, *, supplier_key: UUID, total: int) -> None:
    receipt = models.GoodsReceipt
    await db.exec(
        update(receipt).where(receipt.goods_receipt_key == receipt_key).values(
            goods_receipt_supplier_key=supplier_key, goods_receipt_final_price=total,
        )
    )


async def _update_receipt_status(db: AsyncSession, receipt_key: UUID, status: str) -> None:
    receipt = models.GoodsReceipt
    await db.exec(update(receipt).where(receipt.goods_receipt_key == receipt_key).values(goods_receipt_status=status))


async def update_a_goods_receipt_to_cancelled(db: AsyncSession, receipt_key: UUID) -> None:
    await _update_receipt_status(db, receipt_key, "CANCELLED")


async def update_a_goods_receipt_to_confirmed(db: AsyncSession, receipt_key: UUID) -> None:
    await _update_receipt_status(db, receipt_key, "CONFIRMED")


async def read_a_goods_receipt_detail_exists_for_confirmed_receipts(db: AsyncSession, variant_keys: list[UUID]) -> bool:
    if not variant_keys:
        return False
    detail = models.GoodsReceiptDetail
    receipt = models.GoodsReceipt
    query = (
        select(detail.goods_receipt_detail_key)
        .join(receipt, receipt.goods_receipt_key == detail.goods_receipt_detail_goods_receipt_key)
        .where(detail.goods_receipt_detail_variant_key.in_(variant_keys), receipt.goods_receipt_status == "CONFIRMED")
    )
    return (await db.exec(query.limit(1))).first() is not None


async def read_goods_receipt_totals_by_supplier(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> list[PurchaseTotal]:
    statement = (
        select(
            models.Supplier.supplier_id,
            models.Supplier.supplier_name,
            func.sum(models.GoodsReceipt.goods_receipt_final_price),
        )
        .select_from(models.GoodsReceipt)
        .join(
            models.Supplier, models.GoodsReceipt.goods_receipt_supplier_key == models.Supplier.supplier_key
        )
        .where(
            models.GoodsReceipt.goods_receipt_status == "CONFIRMED",
            models.GoodsReceipt.goods_receipt_created_date >= starts_at,
            models.GoodsReceipt.goods_receipt_created_date < ends_before,
        )
        .group_by(models.Supplier.supplier_key)
        .order_by(models.Supplier.supplier_id)
    )
    result = await db.exec(statement)
    return [PurchaseTotal(code, name, int(amount)) for code, name, amount in result]
