"""Cửa công khai của inventory cho các module khác."""

from datetime import datetime
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from .schemas import PurchaseTotal as PurchaseTotal
from .services import goods_receipts as goods_receipt_service
from .services import stock as stock_service

__all__ = ("PurchaseTotal", "has_confirmed_receipt", "restore_failed_delivery_stock", "get_purchase_totals")


async def has_confirmed_receipt(db: AsyncSession, variant_keys: list[UUID]) -> bool:
    return await goods_receipt_service.has_confirmed_receipt(db, variant_keys)


async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    return await stock_service.restore_failed_delivery_stock(db, variant_lines)


async def get_purchase_totals(db: AsyncSession, starts_at: datetime, ends_before: datetime):
    return await goods_receipt_service.get_purchase_totals(db, starts_at, ends_before)
