"""Truy vấn bảng giỏ hàng của schema shopping: cart, cart_item, cart_merge.

Không truy vấn bảng của module khác.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Uuid, bindparam, text
from sqlalchemy.dialects.postgresql import JSONB

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


_INSERT_CART = text(
    "INSERT INTO shopping.cart (cart_account_key) VALUES (:account_key)"
).bindparams(bindparam("account_key", type_=Uuid()))


async def create_a_cart(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(_INSERT_CART, params={"account_key": account_key})


async def read_a_cart_for_update(db, account_key):
    await db.execute(text("""
        INSERT INTO shopping.cart (cart_account_key) VALUES (:account_key)
        ON CONFLICT (cart_account_key) DO NOTHING
    """), {"account_key": account_key})
    return (await db.execute(text("""
        SELECT cart_key FROM shopping.cart WHERE cart_account_key = :account_key FOR UPDATE
    """), {"account_key": account_key})).scalar_one()


async def read_cart_item_quantities(db, account_key):
    rows = await db.execute(text("""
        SELECT cart_item_variant_key, cart_item_quantity
        FROM shopping.cart JOIN shopping.cart_item ON cart_item_cart_key = cart_key
        WHERE cart_account_key = :account_key ORDER BY cart_item_variant_key
    """), {"account_key": account_key})
    return dict(rows.all())


async def update_a_cart_item_quantity(db, cart_key, variant_key, quantity):
    if quantity <= 0:
        await db.execute(text("""
            DELETE FROM shopping.cart_item
            WHERE cart_item_cart_key = :cart_key AND cart_item_variant_key = :variant_key
        """), {"cart_key": cart_key, "variant_key": variant_key})
        return
    await db.execute(text("""
        INSERT INTO shopping.cart_item (cart_item_cart_key, cart_item_variant_key, cart_item_quantity)
        VALUES (:cart_key, :variant_key, :quantity)
        ON CONFLICT (cart_item_cart_key, cart_item_variant_key)
        DO UPDATE SET cart_item_quantity = EXCLUDED.cart_item_quantity
    """), {"cart_key": cart_key, "variant_key": variant_key, "quantity": quantity})


async def delete_cart_items(db, cart_key, variant_keys) -> None:
    if not variant_keys:
        return
    await db.execute(text("""
        DELETE FROM shopping.cart_item
        WHERE cart_item_cart_key = :cart_key
          AND cart_item_variant_key = ANY(:variant_keys)
    """), {"cart_key": cart_key, "variant_keys": list(variant_keys)})


async def read_a_cart_merge(db, cart_key, merge_key):
    rows = await db.execute(text("""
        SELECT payload_hash, result FROM shopping.cart_merge
        WHERE cart_key = :cart_key AND merge_key = :merge_key
    """), {"cart_key": cart_key, "merge_key": merge_key})
    return rows.one_or_none()


async def create_a_cart_merge(db, cart_key, merge_key, payload_hash, result):
    await db.execute(text("""
        INSERT INTO shopping.cart_merge (cart_key, merge_key, payload_hash, result)
        VALUES (:cart_key, :merge_key, :payload_hash, :result)
    """).bindparams(bindparam("result", type_=JSONB)), {
        "cart_key": cart_key, "merge_key": merge_key, "payload_hash": payload_hash, "result": result,
    })
