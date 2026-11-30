"""Cửa công khai của catalog cho các module khác."""

from collections.abc import Iterable
from functools import lru_cache
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from .service import CatalogService

__all__ = ("get_cart_variants", "get_product_key", "get_products_by_keys")


@lru_cache
def _get_catalog_service() -> CatalogService:
    return CatalogService()


async def get_cart_variants(db: AsyncSession, variant_keys: Iterable[UUID]):
    return await _get_catalog_service().get_cart_variants(db, variant_keys)


async def get_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await _get_catalog_service().get_product_key(db, product_id, include_inactive=include_inactive)


async def get_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
    return await _get_catalog_service().get_products_by_keys(db, product_keys)
