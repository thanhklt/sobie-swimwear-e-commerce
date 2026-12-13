"""Cửa công khai của ordering cho các module khác."""

from datetime import datetime

from .errors import ShippingStatusConflict as ShippingStatusConflict
from .services import sales_stats, shipping_status, staff_orders


async def delivered_variant_sales(db, since: datetime):
    return await sales_stats.delivered_variant_sales(db, since)


async def list_shipping_orders(db):
    return await shipping_status.list_shipping_orders(db)


async def update_shipping_status(db, order_code: str, action: str) -> str:
    return await shipping_status.update_shipping_status(db, order_code, action)


async def get_sales_stats(db, starts_at: datetime, ends_before: datetime):
    return await sales_stats.get_sales_stats(db, starts_at, ends_before)


async def get_variant_revenues(db, starts_at: datetime, ends_before: datetime):
    return await sales_stats.get_variant_revenues(db, starts_at, ends_before)


async def get_customer_revenues(db, starts_at: datetime, ends_before: datetime):
    return await sales_stats.get_customer_revenues(db, starts_at, ends_before)


async def get_staff_revenues(db, starts_at: datetime, ends_before: datetime):
    return await sales_stats.get_staff_revenues(db, starts_at, ends_before)


# UC-41 – bước 2 (specs/use-cases/search/UC-41-portal-global-search.md)
async def search_staff_orders(db, q, limit) -> tuple[list[dict], int]:
    return await staff_orders.search_staff_orders(db, q, limit)
