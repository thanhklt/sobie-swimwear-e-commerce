"""Tầng Repository của module inventory: truy vấn các bảng do module sở hữu:
- inventory.supplier
- inventory.goods_receipt
- inventory.goods_receipt_detail
- inventory.stock

Không truy vấn bảng của module khác.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, text
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.inventory.models import (
    GoodsReceipt,
    GoodsReceiptDetail,
    Stock,
    Supplier,
)
from app.modules.inventory.schemas import PurchaseTotal


async def lock_goods_receipt(db: AsyncSession, receipt_key: UUID) -> GoodsReceipt | None:
    statement = (
        select(GoodsReceipt)
        .where(GoodsReceipt.goods_receipt_key == receipt_key)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await db.exec(statement)).one_or_none()


async def get_receipt_details(
    db: AsyncSession, receipt_key: UUID
) -> list[GoodsReceiptDetail]:
    statement = (
        select(GoodsReceiptDetail)
        .where(GoodsReceiptDetail.goods_receipt_detail_goods_receipt_key == receipt_key)
        .execution_options(populate_existing=True)
    )
    return list((await db.exec(statement)).all())


async def lock_stock_rows(db: AsyncSession, variant_keys: set[UUID]) -> dict[UUID, Stock]:
    statement = (
        select(Stock)
        .where(Stock.stock_variant_key.in_(variant_keys))
        .order_by(Stock.stock_variant_key)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {row.stock_variant_key: row for row in await db.exec(statement)}


async def get_stock(db: AsyncSession, threshold: int) -> dict[UUID, int]:
    statement = select(Stock.stock_variant_key, Stock.stock_quantity).where(
        Stock.stock_quantity <= threshold
    )
    result = await db.exec(statement)
    return {variant_key: quantity for variant_key, quantity in result}


async def get_purchase_totals(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> list[PurchaseTotal]:
    statement = (
        select(
            Supplier.supplier_id,
            Supplier.supplier_name,
            func.sum(GoodsReceipt.goods_receipt_final_price),
        )
        .select_from(GoodsReceipt)
        .join(
            Supplier, GoodsReceipt.goods_receipt_supplier_key == Supplier.supplier_key
        )
        .where(
            GoodsReceipt.goods_receipt_status == "CONFIRMED",
            GoodsReceipt.goods_receipt_created_date >= starts_at,
            GoodsReceipt.goods_receipt_created_date < ends_before,
        )
        .group_by(Supplier.supplier_key)
        .order_by(Supplier.supplier_id)
    )
    result = await db.exec(statement)
    return [PurchaseTotal(code, name, int(amount)) for code, name, amount in result]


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


async def restore_variant_stock(db, variant_key, quantity: int) -> None:
    result = await db.exec(
        text("""
            UPDATE inventory.stock SET stock_quantity = stock_quantity + :quantity
            WHERE stock_variant_key = :variant_key RETURNING stock_key
        """),
        params={"variant_key": variant_key, "quantity": quantity},
    )
    if result.first() is None:
        raise ValueError("Không tìm thấy dòng tồn kho của biến thể cần hoàn.")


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
