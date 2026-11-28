"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Lấy thông tin biến thể và giá bán hiện tại (cho shopping, ordering, reporting).
- Lấy ảnh đại diện của sản phẩm (cho reporting).
- Kiểm tra sản phẩm / biến thể đang bán.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

from collections.abc import Awaitable
from typing import Protocol
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import repository
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.schemas import HomePage, VariantSummary


class CatalogVersionCache(Protocol):
    def incr(self, key: str) -> Awaitable[int]: ...


# UC-34 — Khóa sản phẩm cha trước rồi khóa biến thể trong transaction xác nhận phiếu.
async def lock_products_and_variants(db: AsyncSession, variant_keys: set[UUID]) -> None:
    if await repository.lock_products_and_variants(db, variant_keys) != variant_keys:
        raise ValueError("Có biến thể trong phiếu nhập không còn tồn tại.")


async def bump_catalog_version(cache: CatalogVersionCache) -> None:
    await cache.incr("catalog_version")


# UC-18–UC-20 — Tra thông tin biến thể và giá bán hiện tại cho giỏ hàng và đặt hàng.
# UC-37 Xem dashboard — AC-3, AC-4 và AC-6 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> dict[UUID, VariantSummary]:
    """Tra cứu theo ID, bao gồm biến thể đã ngừng bán."""
    if not variant_keys:
        return {}
    return await repository.get_variants(db, variant_keys)


# UC-37 AC-3 và AC-4 — Tra ảnh đại diện cho sản phẩm bán chạy và các SKU tồn thấp.
async def get_product_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    if not product_codes:
        return {}
    return await repository.get_product_thumbnails(db, product_codes)


async def get_cart_variants(db, variant_keys):
    return await repository.find_cart_variants(db, variant_keys)


def get_home_page() -> HomePage:
    return HOME_PAGE
