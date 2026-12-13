"""Cửa công khai của promotion cho các module khác."""

from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from .services import discounts
from .services import home_vouchers as home_voucher_service


async def product_promotions_for_products(db, product_keys: Iterable[UUID]):
    return await discounts.product_promotions_for_products(db, product_keys)


async def home_vouchers(db, now: datetime):
    return await home_voucher_service.home_vouchers(db, now)


async def consume_promotion(db, promotion_key):
    return await discounts.consume_promotion(db, promotion_key)


async def refund_promotion(db, promotion_key) -> None:
    await discounts.refund_promotion(db, promotion_key)


async def quote_order_discount(db, *args, **kwargs):
    return await discounts.quote_order_discount(db, *args, **kwargs)


async def confirm_order_discount(db, *args, **kwargs):
    return await discounts.confirm_order_discount(db, *args, **kwargs)
