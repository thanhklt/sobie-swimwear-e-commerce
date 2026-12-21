"""Cửa công khai của catalog cho các module khác."""

from asyncio import timeout
from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.dependencies import default_session
from app.redis.engine import get_redis

from . import cache, schemas
from .services import lookups, stock
from .schemas import VariantSummary

if TYPE_CHECKING:
    from .services.lookups import WishlistProduct

__all__ = (
    "search_staff_products",
    "get_cart_variants", "get_product_key", "get_products_by_keys", "get_product_variant_prices",
    "get_wishlist_products", "active_products_for_promotion", "active_product_key",
    "product_ids_for_variants", "quick_add_options", "invalidate_product_list", "invalidate_home_vouchers",
    "get_inventory_variants", "list_inventory_variants", "inventory_categories", "bump_catalog_version",
    "get_variants", "get_product_thumbnails", "find_variant_keys_by_product_name",
    "get_stock", "lock_stock", "deduct_stock", "restore_stock", "get_cost_price", "set_stock",
    "invoice_variant_details",
)


async def get_cart_variants(db: AsyncSession, variant_keys: Iterable[UUID]):
    return await lookups.get_cart_variants(db, variant_keys)


async def find_variant_keys_by_product_name(db: AsyncSession, q: str) -> list[UUID]:
    return await lookups.find_variant_keys_by_product_name(db, q)


async def get_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await lookups.get_product_key(db, product_id, include_inactive=include_inactive)


async def get_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
    return await lookups.get_products_by_keys(db, product_keys)


async def get_product_variant_prices(db: AsyncSession, product_keys: Iterable[UUID]):
    return await lookups.get_product_variant_prices(db, product_keys)


async def active_products_for_promotion(db: AsyncSession):
    return await lookups.active_products_for_promotion(db)


async def active_product_key(db: AsyncSession, product_id: str):
    return await lookups.active_product_key(db, product_id)


async def get_wishlist_products(db: AsyncSession, product_keys: Iterable[UUID]) -> "dict[UUID, WishlistProduct]":
    return await lookups.get_wishlist_products(db, product_keys)


async def product_ids_for_variants(
    db: AsyncSession, variant_keys: Iterable[UUID],
) -> dict[UUID, str]:
    return await lookups.product_ids_for_variants(db, variant_keys)


async def quick_add_options(
    product_ids: Iterable[str], *, db: AsyncSession | None = None,
) -> dict[str, tuple[schemas.QuickAddOption, ...]]:
    return await lookups.quick_add_options(default_session, product_ids, db=db)


async def invalidate_product_list() -> None:
    await cache.invalidate(cache.PRODUCTS)


async def invalidate_home_vouchers() -> None:
    await cache.invalidate(cache.HOME_VOUCHERS)


async def get_inventory_variants(db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False) -> list[dict]:
    return await lookups.get_inventory_variants(db, variant_keys, lock=lock)


async def list_inventory_variants(
    db: AsyncSession, *, q: str = "", category_key: UUID | None = None, offset: int = 0, limit: int | None = 20,
    sort: str = "name_asc", max_quantity: int | None = None,
) -> tuple[list[dict], int]:
    """Liệt kê biến thể tồn kho, lọc sản phẩm theo liên kết danh mục nếu có."""
    return await lookups.list_inventory_variants(
        db, q=q, category_key=category_key, offset=offset, limit=limit, sort=sort, max_quantity=max_quantity,
    )


async def inventory_products(db: AsyncSession, **filters) -> tuple[list[dict], int]:
    return await lookups.inventory_products(db, **filters)


async def inventory_categories(db: AsyncSession) -> list[dict]:
    return await lookups.inventory_categories(db)


async def bump_catalog_version() -> None:
    """Tăng phiên bản dữ liệu công khai sau khi transaction gọi đã commit."""
    async with timeout(1):
        await get_redis().incr("catalog:version")
    # Cache danh sách sản phẩm lưu cả tình trạng còn hàng nên phải xóa khi tồn kho đổi.
    await cache.invalidate(cache.PRODUCTS)


async def get_variants(db: AsyncSession, variant_keys: set[UUID]) -> dict[UUID, VariantSummary]:
    return await lookups.get_variants(db, variant_keys)


async def get_product_thumbnails(db: AsyncSession, product_codes: set[str]) -> dict[str, str]:
    return await lookups.get_product_thumbnails(db, product_codes)


async def get_stock(db: AsyncSession, variant_keys: Iterable[UUID]) -> dict[UUID, int]:
    return await stock.get_stock(db, variant_keys)


async def lock_stock(
    db: AsyncSession, variant_keys: Iterable[UUID], *, mode: Literal["share", "update"],
) -> dict[UUID, dict]:
    return await stock.lock_stock(db, variant_keys, mode=mode)


async def deduct_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> None:
    await stock.deduct_stock(db, variant_key, quantity)


async def restore_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> bool:
    return await stock.restore_stock(db, variant_key, quantity)


async def get_cost_price(db: AsyncSession, variant_key: UUID) -> Decimal:
    return await stock.get_cost_price(db, variant_key)


async def set_stock(
    db: AsyncSession, variant_key: UUID, *, quantity: int, cost_price: int | Decimal,
) -> None:
    await stock.set_stock(db, variant_key, quantity=quantity, cost_price=cost_price)


async def invoice_variant_details(db: AsyncSession, variant_keys):
    return await lookups.invoice_variant_details(db, variant_keys)


# UC-41 – bước 2 (specs/use-cases/search/UC-41-portal-global-search.md)
async def search_staff_products(db, q, limit) -> tuple[list[dict], int]:
    return await lookups.search_staff_products(db, q, limit)
