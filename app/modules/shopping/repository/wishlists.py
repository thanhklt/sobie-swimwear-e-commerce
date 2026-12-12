"""Truy vấn bảng danh sách yêu thích của schema shopping: wishlist, wishlist_item.

Không truy vấn bảng của module khác.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Uuid, bindparam, text
from sqlmodel import select

from app.modules.shopping import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


_INSERT_WISHLIST = text(
    "INSERT INTO shopping.wishlist (wishlist_account_key) VALUES (:account_key)"
).bindparams(bindparam("account_key", type_=Uuid()))


async def create_a_wishlist(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(_INSERT_WISHLIST, params={"account_key": account_key})


async def read_a_wishlist_key(db, account_key: UUID) -> UUID | None:
    rows = await db.execute(text("""
        SELECT wishlist_key FROM shopping.wishlist WHERE wishlist_account_key = :account_key
    """), {"account_key": account_key})
    return rows.scalar_one_or_none()


async def read_a_wishlist_item_exists(db, wishlist_key: UUID, product_key: UUID) -> bool:
    rows = await db.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM shopping.wishlist_item
            WHERE wishlist_item_wishlist_key = :wishlist_key AND wishlist_item_product_key = :product_key
        )
    """), {"wishlist_key": wishlist_key, "product_key": product_key})
    return rows.scalar_one()


async def create_a_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.execute(text("""
        INSERT INTO shopping.wishlist_item (wishlist_item_wishlist_key, wishlist_item_product_key)
        VALUES (:wishlist_key, :product_key)
        ON CONFLICT (wishlist_item_wishlist_key, wishlist_item_product_key) DO NOTHING
    """), {"wishlist_key": wishlist_key, "product_key": product_key})


async def delete_a_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.execute(text("""
        DELETE FROM shopping.wishlist_item
        WHERE wishlist_item_wishlist_key = :wishlist_key AND wishlist_item_product_key = :product_key
    """), {"wishlist_key": wishlist_key, "product_key": product_key})


async def read_wishlist_item_product_keys(db, account_key: UUID, *, newest_first: bool = False) -> list[UUID]:
    product_key = models.WishlistItem.wishlist_item_product_key
    order = (models.WishlistItem.wishlist_item_added_at.desc(), product_key) if newest_first else (product_key,)
    query = (
        select(models.WishlistItem.wishlist_item_product_key)
        .join(models.Wishlist, models.Wishlist.wishlist_key == models.WishlistItem.wishlist_item_wishlist_key)
        .where(models.Wishlist.wishlist_account_key == account_key)
        .order_by(*order)
    )
    return list((await db.exec(query)).all())


async def read_a_wishlist_item_count(db, account_key: UUID) -> int:
    rows = await db.execute(text("""
        SELECT COUNT(*)
        FROM shopping.wishlist
        JOIN shopping.wishlist_item ON wishlist_item_wishlist_key = wishlist_key
        WHERE wishlist_account_key = :account_key
    """), {"account_key": account_key})
    return int(rows.scalar_one() or 0)
