"""Cửa công khai của catalog cho các module khác."""

from asyncio import timeout
from collections.abc import Iterable
from functools import lru_cache
from typing import TYPE_CHECKING
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.redis.engine import get_redis

from .schemas import VariantSummary

if TYPE_CHECKING:
    from .service import CatalogService

__all__ = (
    "get_cart_variants", "get_product_key", "get_products_by_keys",
    "get_inventory_variants", "list_inventory_variants", "inventory_categories", "bump_catalog_version",
    "get_variants", "get_product_thumbnails",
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


async def get_inventory_variants(db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False) -> list[dict]:
    return await _get_catalog_service().get_inventory_variants(db, variant_keys, lock=lock)


async def list_inventory_variants(
    db: AsyncSession, *, q: str = "", category_key: UUID | None = None, offset: int = 0, limit: int | None = 20,
) -> tuple[list[dict], int]:
    return await _get_catalog_service().list_inventory_variants(
        db, q=q, category_key=category_key, offset=offset, limit=limit,
    )


async def inventory_categories(db: AsyncSession) -> list[dict]:
    return await _get_catalog_service().inventory_categories(db)


async def bump_catalog_version() -> None:
    """Tăng phiên bản dữ liệu công khai sau khi transaction gọi đã commit."""
    async with timeout(1):
        await get_redis().incr("catalog:version")


async def get_variants(db: AsyncSession, variant_keys: set[UUID]) -> dict[UUID, VariantSummary]:
    return await _get_catalog_service().get_variants(db, variant_keys)


async def get_product_thumbnails(db: AsyncSession, product_codes: set[str]) -> dict[str, str]:
    return await _get_catalog_service().get_product_thumbnails(db, product_codes)
