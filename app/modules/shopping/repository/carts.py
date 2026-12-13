"""Truy vấn bảng giỏ hàng của schema shopping: cart, cart_item, cart_merge.

Không truy vấn bảng của module khác.
"""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Uuid, any_, delete, literal
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlmodel import select

from app.modules.shopping import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def create_a_cart(db: "AsyncSession", *, account_key: UUID) -> None:
    await db.exec(insert(models.Cart).inline().values(cart_account_key=account_key))


async def read_a_cart_for_update(db, account_key):
    await db.exec(
        insert(models.Cart).inline().values(cart_account_key=account_key)
        .on_conflict_do_nothing(index_elements=[models.Cart.cart_account_key])
    )
    query = (
        select(models.Cart.cart_key)
        .where(models.Cart.cart_account_key == account_key)
        .with_for_update()
    )
    return (await db.exec(query)).one()


async def read_cart_item_quantities(db, account_key):
    query = (
        select(models.CartItem.cart_item_variant_key, models.CartItem.cart_item_quantity)
        .select_from(models.Cart)
        .join(models.CartItem, models.CartItem.cart_item_cart_key == models.Cart.cart_key)
        .where(models.Cart.cart_account_key == account_key)
        .order_by(models.CartItem.cart_item_variant_key)
    )
    return dict((await db.exec(query)).all())


async def update_a_cart_item_quantity(db, cart_key, variant_key, quantity):
    if quantity <= 0:
        await db.exec(delete(models.CartItem).where(
            models.CartItem.cart_item_cart_key == cart_key,
            models.CartItem.cart_item_variant_key == variant_key,
        ))
        return
    stmt = insert(models.CartItem).inline().values(
        cart_item_cart_key=cart_key, cart_item_variant_key=variant_key, cart_item_quantity=quantity,
    )
    await db.exec(stmt.on_conflict_do_update(
        index_elements=[models.CartItem.cart_item_cart_key, models.CartItem.cart_item_variant_key],
        set_={"cart_item_quantity": stmt.excluded.cart_item_quantity},
    ))


async def delete_cart_items(db, cart_key, variant_keys) -> None:
    if not variant_keys:
        return
    keys = literal(list(variant_keys), type_=ARRAY(Uuid()))
    await db.exec(delete(models.CartItem).where(
        models.CartItem.cart_item_cart_key == cart_key,
        models.CartItem.cart_item_variant_key == any_(keys),
    ).execution_options(synchronize_session=False))


async def read_a_cart_merge(db, cart_key, merge_key):
    query = select(models.CartMerge.payload_hash, models.CartMerge.result).where(
        models.CartMerge.cart_key == cart_key, models.CartMerge.merge_key == merge_key,
    )
    return (await db.exec(query)).one_or_none()


async def create_a_cart_merge(db, cart_key, merge_key, payload_hash, result):
    await db.exec(insert(models.CartMerge).inline().values(
        cart_key=cart_key, merge_key=merge_key, payload_hash=payload_hash, result=result,
    ))
