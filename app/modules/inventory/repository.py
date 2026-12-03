"""Tầng Repository của module inventory: truy vấn các bảng do module sở hữu:
- inventory.supplier
- inventory.goods_receipt
- inventory.goods_receipt_detail
- inventory.stock
"""

from sqlalchemy import text, update

from app.modules.inventory import models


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
