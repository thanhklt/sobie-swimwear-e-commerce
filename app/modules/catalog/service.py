"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Lấy thông tin biến thể và giá bán hiện tại (cho shopping, ordering).
- Kiểm tra sản phẩm / biến thể đang bán.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

from uuid import UUID

from app.modules.catalog import repository
from app.modules.catalog.accessory_groups import AccessoryGroup
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.product_stories import make_product_highlights, make_product_story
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


async def get_cart_variants(db, variant_keys):
    return await repository.find_cart_variants(db, variant_keys)


async def get_product_key(db, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await repository.find_product_key(db, product_id, include_inactive=include_inactive)


def get_home_page() -> HomePage:
    return HOME_PAGE


async def get_accessory_index(session_factory) -> tuple[CatalogProductCard, ...]:
    async with session_factory() as db:
        return _product_cards(await repository.list_accessory_cards(db))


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


async def get_accessories_by_group(session_factory, group: AccessoryGroup) -> tuple[CatalogProductCard, ...]:
    async with session_factory() as db:
        return _product_cards(await repository.list_accessories_by_group(db, group.name_patterns))


async def get_navigation_groups(session_factory) -> tuple[CatalogGroup, ...]:
    async with session_factory() as db:
        return tuple(
            CatalogGroup(row.group_key, row.name, row.kind)
            for row in await repository.list_navigation_groups(db)
        )


async def get_catalog_group(
    session_factory, kind: CatalogGroupKind, group_key: UUID,
) -> tuple[str, tuple[CatalogProductCard, ...]] | None:
    async with session_factory() as db:
        group_name = await repository.find_group_name(db, kind, group_key)
        if group_name is None:
            return None
        return group_name, _product_cards(await repository.list_group_products(db, kind, group_key))


# UC-12 Xem chi tiết sản phẩm — Main 2; 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
async def get_product_detail(session_factory, product_id: str) -> ProductDetail | None:
    async with session_factory() as db:
        product = await repository.find_product(db, product_id)
        if product is None:
            return None
        images = await repository.find_product_images(db, product.product_key)
        rows = await repository.find_product_variants(db, product.product_key)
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
                for row in await repository.list_accessories(db)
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
