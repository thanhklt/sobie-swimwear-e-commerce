"""Truy vấn bảng danh sách yêu thích của schema shopping: wishlist, wishlist_item.

Không truy vấn bảng của module khác.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import select

from app.modules.shopping import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def create_a_wishlist(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(insert(models.Wishlist).inline().values(wishlist_account_key=account_key))


async def read_a_wishlist_key(db, account_key: UUID) -> UUID | None:
    query = select(models.Wishlist.wishlist_key).where(models.Wishlist.wishlist_account_key == account_key)
    return (await db.exec(query)).one_or_none()


async def read_a_wishlist_item_exists(db, wishlist_key: UUID, product_key: UUID) -> bool:
    item = select(1).where(
        models.WishlistItem.wishlist_item_wishlist_key == wishlist_key,
        models.WishlistItem.wishlist_item_product_key == product_key,
    )
    return (await db.exec(select(item.exists()))).one()


async def create_a_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.exec(
        insert(models.WishlistItem).inline().values(
            wishlist_item_wishlist_key=wishlist_key, wishlist_item_product_key=product_key,
        ).on_conflict_do_nothing(index_elements=[
            models.WishlistItem.wishlist_item_wishlist_key, models.WishlistItem.wishlist_item_product_key,
        ])
    )


async def delete_a_wishlist_item(db, wishlist_key: UUID, product_key: UUID) -> None:
    await db.exec(delete(models.WishlistItem).where(
        models.WishlistItem.wishlist_item_wishlist_key == wishlist_key,
        models.WishlistItem.wishlist_item_product_key == product_key,
    ))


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
    query = (
        select(func.count())
        .select_from(models.Wishlist)
        .join(models.WishlistItem, models.WishlistItem.wishlist_item_wishlist_key == models.Wishlist.wishlist_key)
        .where(models.Wishlist.wishlist_account_key == account_key)
    )
    return int((await db.exec(query)).one() or 0)
