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


async def list_confirmed_orders(db):
    return await service.list_confirmed_orders(db)


async def handoff_order(db, order_code: str, employee_key) -> bool:
    return await service.handoff_order(db, order_code, employee_key)
