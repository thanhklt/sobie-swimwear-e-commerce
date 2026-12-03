"""Cửa công khai của catalog cho các module khác."""

from collections.abc import Iterable
from functools import lru_cache
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.engine import session_factory

from . import cache, schemas, service

__all__ = (
    "get_cart_variants", "get_product_key", "get_products_by_keys", "get_wishlist_products",
    "product_ids_for_variants", "quick_add_options", "invalidate_product_list", "invalidate_home_vouchers",
)


@lru_cache
def _get_catalog_service() -> service.CatalogService:
    return service.CatalogService(session_factory)


async def get_cart_variants(db: AsyncSession, variant_keys: Iterable[UUID]):
    return await _get_catalog_service().get_cart_variants(db, variant_keys)


async def get_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await _get_catalog_service().get_product_key(db, product_id, include_inactive=include_inactive)


async def get_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
    return await _get_catalog_service().get_products_by_keys(db, product_keys)


async def get_wishlist_products(db: AsyncSession, product_keys: Iterable[UUID]) -> dict[UUID, service.WishlistProduct]:
    return await _get_catalog_service().get_wishlist_products(db, product_keys)


async def product_ids_for_variants(
    db: AsyncSession, variant_keys: Iterable[UUID],
) -> dict[UUID, str]:
    return await _get_catalog_service().product_ids_for_variants(db, variant_keys)


async def quick_add_options(
    product_ids: Iterable[str], *, db: AsyncSession | None = None,
) -> dict[str, tuple[schemas.QuickAddOption, ...]]:
    return await _get_catalog_service().quick_add_options(product_ids, db=db)


async def invalidate_product_list() -> None:
    await cache.invalidate(cache.PRODUCTS)


async def invalidate_home_vouchers() -> None:
    await cache.invalidate(cache.HOME_VOUCHERS)
