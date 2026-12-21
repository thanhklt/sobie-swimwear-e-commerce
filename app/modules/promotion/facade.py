"""Cửa công khai của promotion cho các module khác."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from .services import discounts
from .services import home_vouchers as home_voucher_service


async def product_promotions_for_products(db, product_keys: Iterable[UUID]):
    return await discounts.product_promotions_for_products(db, product_keys)


def affordable_sale_price(sell_price: int, promotion: dict[str, Any] | None) -> int | None:
    return discounts.affordable_sale_price(sell_price, promotion)


def filter_affordable_product_promotions(
    promotions_by_product: dict[UUID, dict[str, Any]],
    product_usages: Iterable[tuple[UUID, int, int]],
) -> dict[UUID, dict[str, Any]]:
    return discounts.filter_affordable_product_promotions(promotions_by_product, product_usages)


async def home_vouchers(db, now: datetime):
    return await home_voucher_service.home_vouchers(db, now)


async def consume_promotion(db, promotion_key):
    return await discounts.consume_promotion(db, promotion_key)


async def consume_campaign_budgets(db, campaign_spends: dict[Any, int]):
    return await discounts.consume_campaign_budgets(db, campaign_spends)


async def refund_promotion(db, promotion_key) -> None:
    await discounts.refund_promotion(db, promotion_key)


async def refund_campaign_budgets(
    db,
    *,
    order_promotion_key: Any = None,
    order_discount_amount: int = 0,
    product_lines: Iterable[tuple[Any, int, int]] = (),
) -> bool:
    return await discounts.refund_campaign_budgets(
        db,
        order_promotion_key=order_promotion_key,
        order_discount_amount=order_discount_amount,
        product_lines=product_lines,
    )


async def quote_order_discount(db, *args, **kwargs):
    return await discounts.quote_order_discount(db, *args, **kwargs)


async def confirm_order_discount(db, *args, **kwargs):
    return await discounts.confirm_order_discount(db, *args, **kwargs)
