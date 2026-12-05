"""Cửa công khai của promotion cho các module khác."""

from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from . import service


async def product_promotions_for_products(db, product_keys: Iterable[UUID]):
    return await service.product_promotions_for_products(db, product_keys)


async def home_vouchers(db, now: datetime):
    return await service.home_vouchers(db, now)


async def consume_promotion(db, promotion_key):
    return await service.consume_promotion(db, promotion_key)


async def product_promotion_discount(db, promotion_key):
    return await service.product_promotion_discount(db, promotion_key)


async def refund_promotion(db, promotion_key) -> None:
    await service.refund_promotion(db, promotion_key)


async def confirm_order_discount(db, *args, **kwargs):
    return await service.confirm_order_discount(db, *args, **kwargs)
