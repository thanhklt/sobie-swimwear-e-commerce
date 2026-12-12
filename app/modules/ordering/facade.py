"""Cửa công khai của ordering cho các module khác."""

from datetime import datetime

from . import service
from .service import ShippingStatusConflict as ShippingStatusConflict


async def delivered_variant_sales(db, since: datetime):
    return await service.delivered_variant_sales(db, since)


async def list_shipping_orders(db):
    return await service.list_shipping_orders(db)


async def update_shipping_status(db, order_code: str, action: str) -> str:
    return await service.update_shipping_status(db, order_code, action)


async def get_sales_stats(db, starts_at: datetime, ends_before: datetime):
    return await service.get_sales_stats(db, starts_at, ends_before)


async def get_variant_revenues(db, starts_at: datetime, ends_before: datetime):
    return await service.get_variant_revenues(db, starts_at, ends_before)


async def get_customer_revenues(db, starts_at: datetime, ends_before: datetime):
    return await service.get_customer_revenues(db, starts_at, ends_before)


async def get_staff_revenues(db, starts_at: datetime, ends_before: datetime):
    return await service.get_staff_revenues(db, starts_at, ends_before)


# UC-41 – bước 2 (specs/use-cases/search/UC-41-portal-global-search.md)
async def search_staff_orders(db, q, limit) -> tuple[list[dict], int]:
    from . import staff_portal_service

    return await staff_portal_service.search_staff_orders(db, q, limit)
