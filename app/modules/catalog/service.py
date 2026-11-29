"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Facade cung cấp cho module khác:
- Lấy thông tin biến thể và khả năng bán cho shopping.
- Kiểm tra sản phẩm / biến thể đang bán.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

from collections.abc import Callable, Iterable
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog.accessory_groups import AccessoryGroup
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.product_stories import make_product_highlights, make_product_story
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import (
    CatalogGroup,
    CatalogGroupKind,
    CatalogProductCard,
    HomePage,
    ProductDetail,
    ProductLink,
    ProductVariant,
)
from app.modules.inventory.service import get_stock

_APPAREL_FEATURES = (
    (("tay dài",), "Tay dài"),
    (("tay ngắn",), "Tay ngắn"),
    (("sát nách",), "Sát nách"),
    (("khóa kéo", "khoá kéo"), "Khóa kéo"),
    (("xỏ ngón",), "Tay áo xỏ ngón"),
    (("liền thân", "monokini"), "Kiểu liền thân"),
    (("2 mảnh", "hai mảnh"), "Kiểu hai mảnh"),
)


class CatalogService:
    def __init__(
        self,
        session_factory: Callable[[], AsyncSession] | None = None,
        repository: CatalogRepository | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._repository = repository if repository is not None else CatalogRepository()

    def _open_session(self) -> AsyncSession:
        if self._session_factory is None:
            raise RuntimeError("CatalogService requires a session factory for storefront reads")
        return self._session_factory()

    async def get_cart_variants(self, db: AsyncSession, variant_keys: Iterable[UUID]):
        return await self._repository.find_cart_variants(db, variant_keys)

    async def get_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
        return await self._repository.find_product_key(db, product_id, include_inactive=include_inactive)

    def get_home_page(self) -> HomePage:
        return HOME_PAGE

    async def get_accessory_index(self) -> tuple[CatalogProductCard, ...]:
        async with self._open_session() as db:
            return _product_cards(await self._repository.list_accessory_cards(db))

    async def get_accessories_by_group(self, group: AccessoryGroup) -> tuple[CatalogProductCard, ...]:
        async with self._open_session() as db:
            return _product_cards(await self._repository.list_accessories_by_group(db, group.name_patterns))

    async def get_navigation_groups(self) -> tuple[CatalogGroup, ...]:
        async with self._open_session() as db:
            return tuple(
                CatalogGroup(row.group_key, row.name, row.kind)
                for row in await self._repository.list_navigation_groups(db)
            )

    async def get_catalog_group(
        self, kind: CatalogGroupKind, group_key: UUID,
    ) -> tuple[str, tuple[CatalogProductCard, ...]] | None:
        async with self._open_session() as db:
            group_name = await self._repository.find_group_name(db, kind, group_key)
            if group_name is None:
                return None
            return group_name, _product_cards(await self._repository.list_group_products(db, kind, group_key))

    # UC-12 Xem chi tiết sản phẩm — Main 2; 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
    async def get_product_detail(self, product_id: str) -> ProductDetail | None:
        async with self._open_session() as db:
            product = await self._repository.find_product(db, product_id)
            if product is None:
                return None
            images = await self._repository.find_product_images(db, product.product_key)
            rows = await self._repository.find_product_variants(db, product.product_key)
            stock = await get_stock(db, [row.variant_key for row in rows])
            variants = tuple(
                ProductVariant(
                    key=row.variant_key,
                    size=row.size_name,
                    price=int(row.variant_sell_price)
                    if row.variant_status == "ACTIVE" and row.variant_sell_price
                    else None,
                    stock=stock.get(row.variant_key, 0),
                )
                for row in rows
            )
            prices = [variant.price for variant in variants if variant.price is not None]
            accessories = ()
            features = ()
            if product.category_name == "Phụ kiện":
                accessories = tuple(
                    ProductLink(row.product_id, row.product_name)
                    for row in await self._repository.list_accessories(db)
                )
            else:
                name = product.product_name.casefold()
                features = tuple(
                    label for keywords, label in _APPAREL_FEATURES
                    if any(keyword in name for keyword in keywords)
                )
            return ProductDetail(
                key=product.product_key,
                product_id=product.product_id,
                name=product.product_name,
                description=product.product_description,
                category_key=product.category_key,
                category=product.category_name,
                gender=product.gender_name,
                features=features + make_product_highlights(
                    product.product_id, product.product_name,
                    product.category_name, product.gender_name,
                ),
                story=make_product_story(product.product_id, product.product_name),
                images=images,
                variants=variants,
                minimum_price=min(prices, default=None),
                maximum_price=max(prices, default=None),
                accessories=accessories,
            )


def _product_cards(rows) -> tuple[CatalogProductCard, ...]:
    return tuple(
        CatalogProductCard(
            product_id=row.product_id,
            name=row.product_name,
            image_url=row.gallery_url,
            minimum_price=int(row.minimum_price) if row.minimum_price is not None else None,
        )
        for row in rows
    )
