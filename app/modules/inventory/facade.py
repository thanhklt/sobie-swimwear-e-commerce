"""Cửa công khai của inventory cho các module khác."""

from collections.abc import Iterable
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from . import service

__all__ = ("get_stock", "restore_failed_delivery_stock")


async def get_stock(db: AsyncSession, variant_keys: Iterable[UUID]) -> dict[UUID, int]:
    return await service.get_stock(db, variant_keys)


async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    return await service.restore_failed_delivery_stock(db, variant_lines)
