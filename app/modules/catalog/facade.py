"""Cửa công khai của catalog cho các module khác."""

from collections.abc import Iterable
from functools import lru_cache
from typing import TYPE_CHECKING
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from .schemas import CatalogVersionCache, VariantSummary

if TYPE_CHECKING:
    from .service import CatalogService

__all__ = (
    "CatalogVersionCache",
    "VariantSummary",
    "bump_catalog_version",
    "get_cart_variants",
    "get_product_key",
    "get_product_thumbnails",
    "get_products_by_keys",
    "get_variants",
    "lock_products_and_variants",
)


@lru_cache
def _get_catalog_service() -> "CatalogService":
    from .service import CatalogService

    return CatalogService()


async def get_cart_variants(db: AsyncSession, variant_keys: Iterable[UUID]):
    return await _get_catalog_service().get_cart_variants(db, variant_keys)


async def get_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await _get_catalog_service().get_product_key(db, product_id, include_inactive=include_inactive)


async def get_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
    return await _get_catalog_service().get_products_by_keys(db, product_keys)


async def lock_products_and_variants(db: AsyncSession, variant_keys: set[UUID]) -> None:
    await _get_catalog_service().lock_products_and_variants(db, variant_keys)


async def bump_catalog_version(cache: CatalogVersionCache) -> None:
    await cache.incr("catalog_version")


async def get_variants(db: AsyncSession, variant_keys: set[UUID]) -> dict[UUID, VariantSummary]:
    return await _get_catalog_service().get_variants(db, variant_keys)


async def get_product_thumbnails(db: AsyncSession, product_codes: set[str]) -> dict[str, str]:
    return await _get_catalog_service().get_product_thumbnails(db, product_codes)
