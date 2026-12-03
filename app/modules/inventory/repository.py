"""Tầng Repository của module inventory: truy vấn các bảng do module sở hữu:
- inventory.supplier
- inventory.goods_receipt
- inventory.goods_receipt_detail
- inventory.stock
"""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Sequence, delete, func, text, update
from sqlalchemy.exc import DBAPIError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.inventory import models
from app.modules.inventory.schemas import PurchaseTotal


async def find_stock_quantities(db, variant_keys):
    if not variant_keys:
        return {}
    rows = await db.execute(text("""
        SELECT stock_variant_key, stock_quantity
        FROM inventory.stock
        WHERE stock_variant_key = ANY(:variant_keys)
    """), {"variant_keys": list(variant_keys)})
    return {row.stock_variant_key: row.stock_quantity for row in rows}


async def lock_stock_quantities(db, variant_keys):
    rows = await db.execute(
        text("""
            SELECT stock_variant_key, stock_quantity
            FROM inventory.stock WHERE stock_variant_key = ANY(:variant_keys)
            ORDER BY stock_variant_key FOR SHARE
        """),
        {"variant_keys": list(variant_keys)},
    )
    return {row.stock_variant_key: row.stock_quantity for row in rows}


async def lock_stock_for_update(db, variant_keys):
    if not variant_keys:
        return {}
    rows = await db.execute(
        text("""
            SELECT stock_variant_key, stock_quantity
            FROM inventory.stock WHERE stock_variant_key = ANY(:variant_keys)
            ORDER BY stock_variant_key FOR UPDATE
        """),
        {"variant_keys": list(variant_keys)},
    )
    return {row.stock_variant_key: row.stock_quantity for row in rows}


async def restore_variant_stock(db, variant_key, quantity: int) -> bool:
    stock = models.Stock
    query = (
        update(stock)
        .where(stock.stock_variant_key == variant_key)
        .values(stock_quantity=stock.stock_quantity + quantity)
        .returning(stock.stock_quantity)
    )
    row = (await db.exec(query)).first()
    if row is None:
        raise ValueError("Không tìm thấy dòng tồn kho của biến thể cần hoàn.")
    return row[0] == quantity > 0


async def deduct_variant_stock(db, variant_key, quantity: int) -> None:
    result = await db.exec(
        text("""
            UPDATE inventory.stock
            SET stock_quantity = stock_quantity - :quantity
            WHERE stock_variant_key = :variant_key AND stock_quantity >= :quantity
            RETURNING stock_key
        """),
        params={"variant_key": variant_key, "quantity": quantity},
    )
    if result.first() is None:
        raise ValueError("Không đủ tồn kho để trừ.")


async def cost_price_for_variant(db, variant_key):
    result = await db.exec(
        text("""
            SELECT stock_cost_price FROM inventory.stock
            WHERE stock_variant_key = :variant_key
        """),
        params={"variant_key": variant_key},
    )
    row = result.first()
    return row[0] if row else 0


_SUPPLIER_NUMBER = Sequence("supplier_number_seq", schema="inventory")
_RECEIPT_NUMBER = Sequence("goods_receipt_number_seq", schema="inventory")


async def _allocate_code(db: AsyncSession, sequence: Sequence, prefix: str, error: str) -> str:
    try:
        number = (await db.exec(select(sequence.next_value()))).one()
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == "2200H":
            raise ValueError(error) from exc
        raise
    return f"{prefix}-{number:04d}"


def _normalized_supplier_name():
    return func.lower(func.btrim(models.Supplier.supplier_name))


async def list_suppliers(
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


async def get_supplier(db: AsyncSession, supplier_key: UUID, *, lock: bool = False) -> dict | None:
    supplier = await _supplier_by_key(db, supplier_key, lock=lock)
    return supplier.model_dump() if supplier is not None else None


async def active_suppliers(db: AsyncSession) -> list[dict]:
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


async def create_supplier(db: AsyncSession, *, name: str, phone_number: str, email: str, address: str) -> dict:
    supplier_id = await _allocate_code(db, _SUPPLIER_NUMBER, "NCC", "supplier_code_exhausted")
    supplier = models.Supplier(supplier_id=supplier_id, **_supplier_fields(name, phone_number, email, address))
    db.add(supplier)
    await db.flush()
    return supplier.model_dump()


async def update_supplier(
    db: AsyncSession, supplier_key: UUID, *, name: str, phone_number: str, email: str, address: str,
) -> dict:
    supplier = await _supplier_by_key(db, supplier_key)
    if supplier is None:
        raise ValueError("supplier_not_found")
    supplier.sqlmodel_update(_supplier_fields(name, phone_number, email, address))
    await db.flush()
    return supplier.model_dump()


async def deactivate_supplier(db: AsyncSession, supplier_key: UUID) -> None:
    supplier = models.Supplier
    await db.exec(update(supplier).where(supplier.supplier_key == supplier_key).values(supplier_status="INACTIVE"))


async def supplier_has_receipts(db: AsyncSession, supplier_key: UUID) -> bool:
    receipt = models.GoodsReceipt
    query = select(receipt.goods_receipt_key).where(receipt.goods_receipt_supplier_key == supplier_key)
    return (await db.exec(query.limit(1))).first() is not None


async def delete_supplier(db: AsyncSession, supplier_key: UUID) -> None:
    supplier = models.Supplier
    await db.exec(delete(supplier).where(supplier.supplier_key == supplier_key))


async def list_receipts(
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


async def get_receipt(db: AsyncSession, receipt_key: UUID, *, lock: bool = False) -> dict | None:
    receipt = models.GoodsReceipt
    query = select(receipt).where(receipt.goods_receipt_key == receipt_key)
    if lock:
        query = query.with_for_update()
    row = (await db.exec(query)).one_or_none()
    return row.model_dump() if row is not None else None


async def receipt_lines(db: AsyncSession, receipt_key: UUID) -> list[dict]:
    line = models.GoodsReceiptDetail
    query = (
        select(line)
        .where(line.goods_receipt_detail_goods_receipt_key == receipt_key)
        .order_by(line.goods_receipt_detail_variant_key)
    )
    return [row.model_dump() for row in await db.exec(query)]


async def create_receipt(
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


async def replace_receipt_lines(db: AsyncSession, receipt_key: UUID, lines: list[dict]) -> None:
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


async def update_receipt(db: AsyncSession, receipt_key: UUID, *, supplier_key: UUID, total: int) -> None:
    receipt = models.GoodsReceipt
    await db.exec(
        update(receipt).where(receipt.goods_receipt_key == receipt_key).values(
            goods_receipt_supplier_key=supplier_key, goods_receipt_final_price=total,
        )
    )


async def set_receipt_status(db: AsyncSession, receipt_key: UUID, status: str) -> None:
    receipt = models.GoodsReceipt
    await db.exec(update(receipt).where(receipt.goods_receipt_key == receipt_key).values(goods_receipt_status=status))


async def get_stocks(db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False) -> list[dict]:
    if not variant_keys:
        return []
    stock = models.Stock
    query = select(stock).where(stock.stock_variant_key.in_(variant_keys)).order_by(stock.stock_variant_key)
    if lock:
        query = query.with_for_update()
    return [row.model_dump() for row in await db.exec(query)]


async def update_stock(db: AsyncSession, variant_key: UUID, *, quantity: int, cost_price: int) -> None:
    stock = models.Stock
    await db.exec(
        update(stock).where(stock.stock_variant_key == variant_key).values(
            stock_quantity=quantity, stock_cost_price=cost_price,
        )
    )


async def has_confirmed_receipt(db: AsyncSession, variant_keys: list[UUID]) -> bool:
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


async def get_low_stock(db: AsyncSession, threshold: int) -> dict[UUID, int]:
    statement = select(models.Stock.stock_variant_key, models.Stock.stock_quantity).where(
        models.Stock.stock_quantity <= threshold
    )
    result = await db.exec(statement)
    return {variant_key: quantity for variant_key, quantity in result}


async def get_purchase_totals(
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
