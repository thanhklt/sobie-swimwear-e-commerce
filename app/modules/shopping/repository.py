"""Tầng Repository của module shopping: truy vấn các bảng do module sở hữu:
- shopping.cart
- shopping.cart_item
- shopping.wishlist
- shopping.wishlist_item

Không truy vấn bảng của module khác.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Uuid, bindparam, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import select

from app.modules.shopping import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


_INSERT_CART = text(
    "INSERT INTO shopping.cart (cart_account_key) VALUES (:account_key)"
).bindparams(bindparam("account_key", type_=Uuid()))

_INSERT_WISHLIST = text(
    "INSERT INTO shopping.wishlist (wishlist_account_key) VALUES (:account_key)"
).bindparams(bindparam("account_key", type_=Uuid()))


async def insert_cart(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(_INSERT_CART, params={"account_key": account_key})


async def insert_wishlist(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(_INSERT_WISHLIST, params={"account_key": account_key})


async def find_wishlist_key(db, account_key: UUID) -> UUID | None:
    rows = await db.execute(text("""
        SELECT wishlist_key FROM shopping.wishlist WHERE wishlist_account_key = :account_key
    """), {"account_key": account_key})
    return rows.scalar_one_or_none()


async def wishlist_has_product(db, wishlist_key: UUID, product_key: UUID) -> bool:
    rows = await db.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM shopping.wishlist_item
            WHERE wishlist_item_wishlist_key = :wishlist_key AND wishlist_item_product_key = :product_key
        )
    """), {"wishlist_key": wishlist_key, "product_key": product_key})
    return rows.scalar_one()


async def insert_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.execute(text("""
        INSERT INTO shopping.wishlist_item (wishlist_item_wishlist_key, wishlist_item_product_key)
        VALUES (:wishlist_key, :product_key)
        ON CONFLICT (wishlist_item_wishlist_key, wishlist_item_product_key) DO NOTHING
    """), {"wishlist_key": wishlist_key, "product_key": product_key})


async def delete_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.execute(text("""
        DELETE FROM shopping.wishlist_item
        WHERE wishlist_item_wishlist_key = :wishlist_key AND wishlist_item_product_key = :product_key
    """), {"wishlist_key": wishlist_key, "product_key": product_key})


async def list_wishlist_product_keys(db, account_key: UUID, *, newest_first: bool = False) -> list[UUID]:
    product_key = models.WishlistItem.wishlist_item_product_key
    order = (models.WishlistItem.wishlist_item_added_at.desc(), product_key) if newest_first else (product_key,)
    query = (
        select(models.WishlistItem.wishlist_item_product_key)
        .join(models.Wishlist, models.Wishlist.wishlist_key == models.WishlistItem.wishlist_item_wishlist_key)
        .where(models.Wishlist.wishlist_account_key == account_key)
        .order_by(*order)
    )
    return list((await db.exec(query)).all())


async def count_wishlist_items(db, account_key: UUID) -> int:
    rows = await db.execute(text("""
        SELECT COUNT(*)
        FROM shopping.wishlist
        JOIN shopping.wishlist_item ON wishlist_item_wishlist_key = wishlist_key
        WHERE wishlist_account_key = :account_key
    """), {"account_key": account_key})
    return int(rows.scalar_one() or 0)


async def lock_cart(db, account_key):
    await db.execute(text("""
        INSERT INTO shopping.cart (cart_account_key) VALUES (:account_key)
        ON CONFLICT (cart_account_key) DO NOTHING
    """), {"account_key": account_key})
    return (await db.execute(text("""
        SELECT cart_key FROM shopping.cart WHERE cart_account_key = :account_key FOR UPDATE
    """), {"account_key": account_key})).scalar_one()


async def cart_quantities(db, account_key):
    rows = await db.execute(text("""
        SELECT cart_item_variant_key, cart_item_quantity
        FROM shopping.cart JOIN shopping.cart_item ON cart_item_cart_key = cart_key
        WHERE cart_account_key = :account_key ORDER BY cart_item_variant_key
    """), {"account_key": account_key})
    return dict(rows.all())


async def set_cart_quantity(db, cart_key, variant_key, quantity):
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


async def delete_cart_variants(db, cart_key, variant_keys) -> None:
    if not variant_keys:
        return
    await db.execute(text("""
        DELETE FROM shopping.cart_item
        WHERE cart_item_cart_key = :cart_key
          AND cart_item_variant_key = ANY(:variant_keys)
    """), {"cart_key": cart_key, "variant_keys": list(variant_keys)})


async def find_cart_merge(db, cart_key, merge_key):
    rows = await db.execute(text("""
        SELECT payload_hash, result FROM shopping.cart_merge
        WHERE cart_key = :cart_key AND merge_key = :merge_key
    """), {"cart_key": cart_key, "merge_key": merge_key})
    return rows.one_or_none()


async def record_cart_merge(db, cart_key, merge_key, payload_hash, result):
    await db.execute(text("""
        INSERT INTO shopping.cart_merge (cart_key, merge_key, payload_hash, result)
        VALUES (:cart_key, :merge_key, :payload_hash, :result)
    """).bindparams(bindparam("result", type_=JSONB)), {
        "cart_key": cart_key, "merge_key": merge_key, "payload_hash": payload_hash, "result": result,
    })
