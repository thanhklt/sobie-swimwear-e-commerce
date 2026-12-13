from collections.abc import Iterable
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog.repository import variants as variant_repository


async def get_stock(db: AsyncSession, variant_keys: Iterable[UUID]) -> dict[UUID, int]:
    return await variant_repository.read_variants_stock(db, variant_keys)


async def lock_stock(
    db: AsyncSession, variant_keys: Iterable[UUID], *, mode: Literal["share", "update"],
) -> dict[UUID, dict]:
    return await variant_repository.read_variants_stock_for_update(db, variant_keys, mode=mode)


async def deduct_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> None:
    await variant_repository.update_a_variant_deduct_stock(db, variant_key, quantity)


async def restore_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> bool:
    return await variant_repository.update_a_variant_restore_stock(db, variant_key, quantity)


async def get_cost_price(db: AsyncSession, variant_key: UUID) -> Decimal:
    return await variant_repository.read_a_variant_cost_price(db, variant_key)


async def set_stock(
    db: AsyncSession, variant_key: UUID, *, quantity: int, cost_price: int | Decimal,
) -> None:
    await variant_repository.update_a_variant_stock(db, variant_key, quantity=quantity, cost_price=cost_price)
