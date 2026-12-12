"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Facade cung cấp cho module khác:
- Lấy thông tin biến thể và khả năng bán cho shopping, ordering, reporting.
- Lấy ảnh đại diện của sản phẩm cho reporting.
- Kiểm tra trạng thái sản phẩm và khả năng mua theo size.
"""

import asyncio
import logging
import re
import unicodedata
from collections import defaultdict
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID, uuid4

from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.transaction import transaction
from app.modules.catalog import _hard_code_value as size_data
from app.modules.catalog import cache, models, repository, schemas
from app.modules.catalog import gallery_storage
from app.modules.catalog._hard_code_value import SIZES_BY_TYPE, SIZE_TYPE_LABELS, SIZE_TYPES
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import (
    AccessoryEditorial,
    CatalogGroup,
    HomePage,
    ProductDetail,
    ProductVariant,
    SizeGuide,
    VariantSummary,
)
from app.modules.inventory import facade as inventory
from app.shared.money import discounted_price

NOTICE = "Demo catalog: chưa tích hợp tồn kho, khuyến mãi, bán chạy, giỏ hàng và yêu thích."
_logger = logging.getLogger(__name__)
_BANNER_DIR = Path(__file__).resolve().parents[2] / "static" / "images" / "collections"
_BANNER_PREFIX = "/static/images/collections/"
_MAX_BANNER_BYTES = 5 * 1024 * 1024
_BANNER_FILENAME = re.compile(r"[a-zA-Z0-9_-]+\.(?:jpe?g|png|webp)")
_COLLECTION_PAGE_SIZE = 7


@dataclass(frozen=True)
class WishlistProduct:
    product_id: str
    product_name: str
    gallery_url: str | None
    availability: Literal["AVAILABLE", "OUT_OF_STOCK", "DISCONTINUED"]
    min_price: int | None = None
    has_price_range: bool = False


_TAXONOMY_TABLES = {
    "categories": "category",
    "collections": "collection",
    "genders": "gender",
    "sizes": "size",
}
_STOREFRONT_FILTERS = {
    "category": "categories",
    "collection": "collections",
    "gender": "genders",
    "size": "sizes",
}

_APPAREL_FEATURES = (
    (("tay dài",), "Tay dài"),
    (("tay ngắn",), "Tay ngắn"),
    (("sát nách",), "Sát nách"),
    (("khóa kéo", "khoá kéo"), "Khóa kéo"),
    (("xỏ ngón",), "Tay áo xỏ ngón"),
    (("liền thân", "monokini"), "Kiểu liền thân"),
    (("2 mảnh", "hai mảnh"), "Kiểu hai mảnh"),
)


# Nhận diện phụ kiện và chọn nội dung bảo quản, bảng size tương ứng.
_ACCESSORY_PROFILES = (
    (
        re.compile(r"^Chân vịt", re.IGNORECASE), "fins",
        AccessoryEditorial(
            label="Chân vịt",
            wash="Xả bằng nước ngọt ngay sau khi dùng để loại bỏ clo, muối và cát.",
            care="Tránh vật sắc nhọn như móng tay, kẹp tóc và đồ trang sức.",
        ),
    ),
    (
        re.compile(r"^Kính bơi", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Kính bơi",
            wash="Xả kính nhẹ nhàng bằng nước sạch sau khi bơi.",
            care="Tránh chạm hoặc chà mặt trong tròng kính. Để kính khô tự nhiên trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Nón bơi", re.IGNORECASE), "head",
        AccessoryEditorial(
            label="Nón bơi",
            wash="Xả nón bằng nước sạch, mát sau khi dùng.",
            care="Để nón khô tự nhiên. Dùng đầu ngón tay khi đội và tháo nón để tránh móng tay làm rách silicone.",
        ),
    ),
    (
        re.compile(r"^Nón chống nắng", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Nón chống nắng",
            wash="Vệ sinh theo nhãn chăm sóc của từng mẫu, sau đó phơi thoáng.",
            care="Giữ đúng dáng vành và để nón khô trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Giày đi biển", re.IGNORECASE), "shoes",
        AccessoryEditorial(
            label="Giày đi biển",
            wash="Rửa giày bằng nước ngọt sau khi đi biển để loại bỏ cát, muối và clo.",
            care="Để giày khô hoàn toàn ở nơi thoáng trước khi cuộn hoặc cất.",
        ),
    ),
    (
        re.compile(r"^SET Mặt nạ lặn biển", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Mặt nạ & ống thở",
            wash="Xả mặt nạ và ống thở bằng nước sạch sau khi sử dụng.",
            care="Để các bộ phận ráo trước khi cất. Tránh đặt mặt kính chung với vật sắc cạnh.",
        ),
    ),
    (
        re.compile(r"^Khăn bơi", re.IGNORECASE), "dimensions",
        AccessoryEditorial(
            label="Khăn bơi",
            wash="Giặt theo nhãn chăm sóc của khăn và phơi thoáng.",
            care="Để khăn khô trước khi gấp hoặc cất cùng đồ bơi.",
        ),
    ),
    (
        re.compile(r"Poncho", re.IGNORECASE), "dimensions",
        AccessoryEditorial(
            label="Áo choàng tắm",
            wash="Giặt theo nhãn chăm sóc của áo choàng và phơi thoáng.",
            care="Chờ áo choàng khô rồi mới gấp để cất.",
        ),
    ),
    (
        re.compile(r"^(Túi khô|Balo)", re.IGNORECASE), None,
        AccessoryEditorial(
            label="Túi & balo chống nước",
            wash="Xả cát, muối và bụi bằng nước sạch sau khi sử dụng.",
            care="Để túi khô hẳn cả trong lẫn ngoài trước khi cất.",
        ),
    ),
    (
        re.compile(r"^Túi đi biển", re.IGNORECASE), "bag",
        AccessoryEditorial(
            label="Túi đi biển",
            wash="Làm sạch cát và vết bẩn trên túi bằng khăn mềm.",
            care="Phơi thoáng trước khi gấp hoặc cất.",
        ),
    ),
    (
        re.compile(r"^Mút (nâng )?ngực", re.IGNORECASE), "pads",
        AccessoryEditorial(
            label="Mút ngực",
            wash="Vệ sinh nhẹ nhàng theo nhãn chăm sóc của sản phẩm.",
            care="Để miếng mút khô tự nhiên và giữ phẳng khi cất.",
        ),
    ),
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
        return await self._repository.read_variants_for_cart(db, variant_keys)

    async def find_variant_keys_by_product_name(self, db: AsyncSession, q: str) -> list[UUID]:
        return await self._repository.read_variants_keys_by_product_name(db, q)

    async def get_products_by_keys(self, db: AsyncSession, product_keys: Iterable[UUID]):
        return await self._repository.read_products_by_keys(db, product_keys)

    async def get_product_variant_prices(
        self, db: AsyncSession, product_keys: Iterable[UUID],
    ) -> dict[UUID, list[dict[str, object]]]:
        return await self._repository.read_variants_prices_for_products(db, product_keys)

    async def get_wishlist_products(
        self, db: AsyncSession, product_keys: Iterable[UUID],
    ) -> dict[UUID, WishlistProduct]:
        products = await self._repository.read_products_by_keys(db, product_keys)
        variants = await self._repository.read_variants_for_wishlist(db, products) if products else []
        sellable_variants = [
            (product_key, variant_key)
            for product_key, variant_key, price in variants
            if products[product_key].product_status == "ACTIVE" and price is not None and price > 0
        ]
        stock = await get_stock(db, [key for _, key in sellable_variants]) if sellable_variants else {}
        stock_by_product: dict[UUID, int] = defaultdict(int)
        for product_key, variant_key in sellable_variants:
            stock_by_product[product_key] += stock.get(variant_key, 0)

        prices_by_product: dict[UUID, set[int]] = defaultdict(set)
        for product_key, _, price in variants:
            if price is not None and price > 0:
                prices_by_product[product_key].add(int(price))

        result = {}
        for key, product in products.items():
            if key not in stock_by_product:
                availability = "DISCONTINUED"
            elif stock_by_product[key] == 0:
                availability = "OUT_OF_STOCK"
            else:
                availability = "AVAILABLE"
            prices = prices_by_product[key]
            result[key] = WishlistProduct(
                product.product_id, product.product_name, product.gallery_url, availability,
                min_price=min(prices, default=None), has_price_range=len(prices) > 1,
            )
        return result

    async def get_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
        return await self._repository.read_a_product_key(db, product_id, include_inactive=include_inactive)

    async def product_ids_for_variants(
        self, db: AsyncSession, variant_keys: Iterable[UUID],
    ) -> dict[UUID, str]:
        return await self._repository.read_variants_product_ids(db, variant_keys)

    # UC-18–UC-20 — Tra thông tin biến thể và giá bán hiện tại cho giỏ hàng và đặt hàng.
    # UC-37 Xem dashboard — AC-3 (specs/use-cases/reporting/UC-37-view-dashboard.md)
    async def get_variants(
        self, db: AsyncSession, variant_keys: set[UUID]
    ) -> dict[UUID, VariantSummary]:
        """Tra cứu theo ID, bao gồm biến thể thuộc sản phẩm đã ngừng bán."""
        if not variant_keys:
            return {}
        return await self._repository.read_variants(db, variant_keys)

    # UC-37 AC-3 và AC-4 — Tra ảnh đại diện cho sản phẩm bán chạy và các SKU tồn thấp.
    async def get_product_thumbnails(
        self, db: AsyncSession, product_codes: set[str]
    ) -> dict[str, str]:
        if not product_codes:
            return {}
        return await self._repository.read_products_thumbnails(db, product_codes)

    # UC-09 Xem trang chủ — Bước 3, ưu tiên sản phẩm còn hàng và hiển thị banner theo vị trí (specs/use-cases/catalog/UC-09-view-home-page.md)
    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def get_home_page(self) -> HomePage:
        from app.modules.promotion import facade as promotion
        from app.modules.reporting import facade as reporting

        async with self._read_session() as db:
            ranked = await reporting.get_top_sellers(db)
            best_rows = await self._repository.read_products_for_home(
                db, 15, product_ids=[seller.product_id for seller in ranked[:15]],
            )
            products = await self._storefront_products(db)
            cards = await self._home_cards(db, best_rows, products)
            best_cards = [cards[row.product_key] for row in best_rows]
            best_cards.sort(key=lambda card: card.out_of_stock)
            new_rows = _sort_products(products, "newest")[:8]
            taxa = await self._storefront_taxa(db)
            home_collections = sorted(
                (item for item in taxa.collections if item.home_order_no is not None),
                key=lambda item: item.home_order_no,
            )
            vouchers = await cache.read(cache.HOME_VOUCHERS, cache.VOUCHERS)
            if vouchers is None:
                rows, boundary = await promotion.home_vouchers(db, datetime.now(UTC))
                vouchers = tuple(schemas.HomeCoupon(code, percent, int(threshold)) for code, percent, threshold in rows)
                ttl = cache.voucher_ttl(boundary - datetime.now(UTC) if boundary is not None else None)
                await cache.write(cache.HOME_VOUCHERS, cache.VOUCHERS, vouchers, ttl=ttl)
            return HomePage(
                best_sellers=tuple(best_cards[:4]),
                new_arrivals=tuple(
                    _listing_card(row)
                    for row in new_rows
                ),
                categories=HOME_CATEGORY_TILES,
                collections=tuple(
                    schemas.HomeCollectionBanner(
                        item.name, item.banner_description, item.banner_image, item.name,
                        f"/products?{urlencode({'collection': item.name})}",
                    )
                    for item in home_collections
                ),
                coupons=vouchers,
            )

    async def _product_availability(self, db: AsyncSession, rows):
        from app.modules.promotion import facade as promotion

        rows_by_key = {row.product_key: row for row in rows}
        if not rows_by_key:
            return {}
        discounts = await promotion.product_promotions_for_products(db, rows_by_key)
        stock = await get_stock(db, {key for row in rows_by_key.values() for key in row.variant_keys})
        return {
            key: (
                Decimal(discounts[key]["discount_percentage"]) if key in discounts else None,
                {variant_key for variant_key in row.variant_keys if stock.get(variant_key, 0) > 0},
            )
            for key, row in rows_by_key.items()
        }

    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def _home_cards(
        self, db: AsyncSession, rows, products: list[cache.Product] | None = None,
    ) -> dict[UUID, schemas.HomeProductCard]:
        availability = await self._product_availability(db, rows)
        product_ids = {row.product_id for row in rows}
        options = (
            await self.quick_add_options(product_ids, db=db)
            if products is None else _quick_add_by_id(products, product_ids)
        )
        cards = {}
        for row in rows:
            percent, in_stock = availability[row.product_key]
            cards[row.product_key] = _home_card(
                row.product_id, row.product_name, row.image_url, int(row.min_price), int(row.max_price),
                percent, not in_stock, options.get(row.product_id, ()),
            )
        return cards

    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def quick_add_options(
        self, product_ids: Iterable[str], *, db: AsyncSession | None = None,
    ) -> dict[str, tuple[schemas.QuickAddOption, ...]]:
        ids = set(product_ids)
        if not ids:
            return {}
        if db is None:
            async with self._read_session() as session:
                products = await self._storefront_products(session)
        else:
            products = await self._storefront_products(db)
        return _quick_add_by_id(products, ids)

    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def _storefront_products(self, db: AsyncSession) -> list[cache.Product]:
        products = await cache.read(cache.PRODUCTS, cache.PRODUCT_LIST)
        if products is not None:
            return products

        rows = await self._repository.read_products_for_storefront(db)
        keys = [row.product_key for row in rows]
        categories = await self._repository.read_products_taxonomies(db, "categories", keys) if keys else {}
        collections = await self._repository.read_products_taxonomies(db, "collections", keys) if keys else {}
        availability = await self._product_availability(db, rows)
        products = []
        for row in rows:
            percent, in_stock = availability[row.product_key]
            products.append(cache.Product(
                product_key=row.product_key, product_id=row.product_id, product_name=row.product_name,
                product_description=row.product_description, product_created_at=row.product_created_at,
                image=row.image, min_price=int(row.min_price), max_price=int(row.max_price),
                categories=categories.get(row.product_key, []),
                gender=cache.Taxon(key=row.product_gender_key, name=row.gender_name),
                collections=collections.get(row.product_key, []),
                size_keys=row.size_keys, sellable_size_keys=row.sellable_size_keys,
                discount_percent=percent, out_of_stock=not in_stock,
                variants=[
                    cache.CardVariant(variant_key=key, size_name=name, in_stock=key in in_stock)
                    for key, name in zip(row.variant_keys, row.variant_size_names, strict=True)
                ],
            ))
        await cache.write(cache.PRODUCTS, cache.PRODUCT_LIST, products)
        return products

    async def _storefront_taxa(self, db: AsyncSession) -> cache.Taxa:
        taxa = await cache.read(cache.TAXA, cache.TAXONOMIES)
        if taxa is None:
            taxa = cache.Taxa(
                categories=await self._repository.read_taxonomies(db, "categories"),
                collections=await self._repository.read_collections_for_staff(db),
                genders=await self._repository.read_taxonomies(db, "genders"),
                sizes=await self._repository.read_taxonomies(db, "sizes"),
                navigation=tuple(
                    CatalogGroup(row.group_key, row.name, row.kind)
                    for row in await self._repository.read_taxonomies_for_navigation(db)
                ),
            )
            await cache.write(cache.TAXA, cache.TAXONOMIES, taxa)
        return taxa

    # UC-10 Xem sản phẩm theo danh mục — Bước 1, tải mọi danh mục theo tên cho menu (specs/use-cases/catalog/UC-10-browse-category.md)
    async def get_navigation_groups(self) -> tuple[CatalogGroup, ...]:
        async with self._open_session() as db:
            return (await self._storefront_taxa(db)).navigation

    # UC-12 Xem chi tiết sản phẩm — Main 2; 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def get_product_detail(self, product_id: str) -> ProductDetail | None:
        from app.modules.promotion import facade as promotion

        async with self._open_session() as db:
            product = await self._repository.read_a_product(db, product_id)
            if product is None:
                return None
            images = await self._repository.read_galleries_for_product(db, product.product_key)
            rows = await self._repository.read_variants_for_product(db, product.product_key)
            stock = await get_stock(db, [row.variant_key for row in rows])
            has_price = any((row.variant_sell_price or 0) > 0 for row in rows)
            discounts = await promotion.product_promotions_for_products(db, [product.product_key]) if has_price else {}
            discount = discounts.get(product.product_key)
            percent = Decimal(discount["discount_percentage"]) if discount else None
            variants = []
            for row in rows:
                price = (
                    int(row.variant_sell_price)
                    if (row.variant_sell_price or 0) > 0
                    else None
                )
                variants.append(ProductVariant(
                    key=row.variant_key,
                    size=row.size_name,
                    price=price,
                    stock=stock.get(row.variant_key, 0),
                    sale_price=discounted_price(price, percent) if price is not None and percent is not None else None,
                ))
            variants = tuple(variants)
            prices = [variant.price for variant in variants if variant.price is not None]
            sale_prices = [variant.sale_price for variant in variants if variant.sale_price is not None]
            traits = ()
            accessory_editorial = None
            size_guide = None
            for pattern, guide_kind, editorial in _ACCESSORY_PROFILES:
                if pattern.search(product.product_name):
                    accessory_editorial = editorial
                    if guide_kind is not None:
                        size_guide = _accessory_size_guide(guide_kind, editorial.label, product.product_name, variants)
                    break
            else:
                name = product.product_name.casefold()
                traits = tuple(
                    label for keywords, label in _APPAREL_FEATURES
                    if any(keyword in name for keyword in keywords)
                )
                size_guide = _apparel_size_guide(product.gender_name, variants)
            related = await self._repository.read_products_related(
                db, product.product_key, gender_key=product.product_gender_key, category_key=product.product_category_key,
            )
            related_ids = {row.product_id for row in related}
            listed = await self._storefront_products(db) if related_ids else ()
            cards = {row.product_id: _listing_card(row) for row in listed if row.product_id in related_ids}
            return ProductDetail(
                key=product.product_key,
                product_id=product.product_id,
                name=product.product_name,
                description=product.product_description,
                category_key=product.product_category_key,
                category=product.category_name,
                gender=product.gender_name,
                traits=traits,
                images=images,
                variants=variants,
                minimum_price=min(prices, default=None),
                maximum_price=max(prices, default=None),
                minimum_sale_price=min(sale_prices, default=None),
                maximum_sale_price=max(sale_prices, default=None),
                discount_percent=percent if sale_prices else None,
                related=tuple(cards[row.product_id] for row in related if row.product_id in cards),
                size_guide=size_guide,
                accessory_editorial=accessory_editorial,
            )

    # UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 3, 6 (specs/use-cases/catalog/UC-13-view-info-pages.md)
    async def get_info_page(self, slug: schemas.InfoPageSlug) -> dict[str, str | tuple[SizeGuide, ...]]:
        if slug == "size-guide":
            return {
                "title": "Bảng size SOBIE",
                "apparel_guides": tuple(size_data.APPAREL_GUIDES.values()),
                "accessory_guides": (size_data.FIN_GUIDE, size_data.SHOE_GUIDE),
            }
        titles = {"about": "Giới thiệu", "policy": "Chính sách", "faq": "Câu hỏi thường gặp"}
        return {"title": titles[slug]}

    # UC-11 Tìm kiếm sản phẩm — Bước 4 và 5d, ưu tiên còn hàng trước tiêu chí sắp xếp và phân trang (specs/use-cases/catalog/UC-11-search-products.md)
    # UC-10 Xem sản phẩm theo danh mục — Bước 4, ưu tiên còn hàng trước tiêu chí sắp xếp (specs/use-cases/catalog/UC-10-browse-category.md)
    # UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
    async def search_products(self, query: schemas.SearchQuery) -> dict:
        filters = {}
        product_filters = {"sort": query.sort or "newest"}
        if query.q:
            product_filters["q"] = query.q

        async with self._read_session() as db:
            if query.best_sellers:
                from app.modules.reporting import facade as reporting

                ranked = await reporting.get_top_sellers(db)
                eligible = await self._repository.read_products_for_home(
                    db, 10, product_ids=[seller.product_id for seller in ranked[:15]],
                )
                product_filters["product_ids"] = [row.product_id for row in eligible]
                filters["best_sellers"] = query.best_sellers

            if query.best_sellers:
                taxa = await self._taxonomies(db)
            else:
                snapshot = await self._storefront_taxa(db)
                taxa = {
                    kind: [{"key": item.key, "name": item.name} for item in getattr(snapshot, kind)]
                    for kind in _TAXONOMY_TABLES
                }
            for field, kind in _STOREFRONT_FILTERS.items():
                value = getattr(query, field)
                if not value:
                    continue
                names = [value] if isinstance(value, str) else list(dict.fromkeys(value))
                matches = (
                    await self._repository.read_taxonomies_by_names(db, kind, names)
                    if query.best_sellers else _match_taxa(taxa[kind], names)
                )
                if not matches:
                    continue
                if isinstance(value, list):
                    filters[field] = [row["name"] for row in matches]
                    product_filters[f"{field}_keys"] = [row["key"] for row in matches]
                else:
                    filters[field] = matches[0]["name"]
                    product_filters[f"{field}_key"] = matches[0]["key"]

            if query.best_sellers:
                cards = await self._home_cards(db, eligible)
                cards_by_id = {card.product_id: card for card in cards.values()}
                rows = await self._repository.read_products(db, product_filters)
                items = [cards_by_id[row["product_id"]] for row in rows if row["product_id"] in cards_by_id]
                if query.sort is None:
                    rank = {product_id: index for index, product_id in enumerate(product_filters["product_ids"])}
                    items.sort(key=lambda item: rank[item.product_id])
                elif query.sort in ("price_asc", "price_desc"):
                    items = sorted(
                        sorted(items, key=lambda item: item.product_id),
                        key=_card_price, reverse=query.sort == "price_desc",
                    )
                items.sort(key=lambda item: item.out_of_stock)
            else:
                products = await self._storefront_products(db)
                items = [
                    _listing_card(row)
                    for row in _filter_products(products, product_filters)
                ]

        lower, upper = query.min_price, query.max_price
        domain = [_card_price(item) for item in items]
        domain.extend(bound for bound in (lower, upper) if bound is not None)
        if lower is not None or upper is not None:
            items = [
                item for item in items
                if (lower is None or _card_price(item) >= lower)
                and (upper is None or _card_price(item) <= upper)
            ]
        page, pages, window = _pagination(len(items), query.page, page_size=12)
        pagination_filters = [
            (field, name)
            for field, value in filters.items()
            for name in (value if isinstance(value, list) else [value])
        ]
        if query.q:
            pagination_filters.append(("q", query.q))
        if query.sort:
            pagination_filters.append(("sort", query.sort))
        if lower is not None:
            pagination_filters.append(("min_price", lower))
        if upper is not None:
            pagination_filters.append(("max_price", upper))
        return {
            "items": tuple(items[window]),
            "filters": {
                **filters,
                "q": query.q,
                "sort": query.sort or ("" if query.best_sellers else "newest"),
                "min_price": lower if lower is not None else "",
                "max_price": upper if upper is not None else "",
            },
            "pagination_filters": pagination_filters,
            "taxa": taxa,
            "total": len(items),
            "pages": pages,
            "page": page,
            "staff": False,
            "price_filter": {"min": min(domain, default=0), "max": max(domain, default=0)},
        }

    # UC-14 Quản lý sản phẩm — Bước 1, tìm kiếm và lọc sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
    async def list_staff_products(self, query: schemas.StaffProductListQuery) -> dict:
        filters = query.model_dump(exclude={"page"}, exclude_none=True)
        async with self._read_session() as db:
            items = await self._repository.read_products(db, filters, staff=True)
            categories = await self._repository.read_taxonomies(db, "categories")
        page, pages, window = _pagination(len(items), query.page, page_size=20)
        return {
            "items": items[window],
            "filters": filters,
            "categories": categories,
            "total": len(items),
            "pages": pages,
            "page": page,
            "staff": True,
        }

    async def _taxonomies(self, db: AsyncSession) -> dict:
        return {kind: await self._repository.read_taxonomies(db, kind) for kind in _TAXONOMY_TABLES}

    # UC-17 Quản lý danh mục và bộ sưu tập — Bước 2 và luồng 2a/2c, lọc hai khung danh mục và bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def get_taxonomy_page(
        self, kind: schemas.TaxonomyKind, query: schemas.TaxonomyListQuery | None = None,
        *, required_key: UUID | None = None,
    ) -> dict:
        query = query if query is not None else schemas.TaxonomyListQuery()
        q = query.q
        sort = query.sort or "count_desc"
        async with self._read_session() as db:
            home_collections = []
            if kind == "collections":
                home_collections = await self._repository.read_collections_for_staff(db)
                items = self._match_collection_names(home_collections, await self._collection_name_keys(db, q))
            else:
                items = await self._repository.read_taxonomies(db, kind, q)
            if required_key is not None:
                await self._require_taxonomy_item(db, kind, required_key)
            categories = items if kind == "categories" and not q else await self._repository.read_taxonomies(db, "categories")
            creation_products = []
            if kind == "collections":
                creation_products = await self._repository.read_products(db, {"sort": "name_asc"}, staff=True)
                memberships = await self._repository.read_products_taxonomies(
                    db, "collections", [product["product_key"] for product in creation_products],
                ) if creation_products else {}
                for product in creation_products:
                    product["collections"] = memberships.get(product["product_key"], [])
            items = await self._sort_taxonomy_items(db, kind, items, sort)
            context = {
                "kind": kind, "q": q, "sort": sort, "home_collections": home_collections,
                "categories": categories,
                "size_types": SIZE_TYPES, "size_type_labels": SIZE_TYPE_LABELS,
                "creation_products": creation_products,
                "creation_categories": categories if kind == "collections" else [],
                "creation_collections": home_collections,
            }
            context.update(await self._taxonomy_panels(db, kind, items, query))
            return context

    async def _collection_name_keys(self, db: AsyncSession, q: str) -> set[UUID] | None:
        if q:
            return {row["key"] for row in await self._repository.read_taxonomies(db, "collections", q)}
        return None

    @staticmethod
    def _match_collection_names(items: list[dict], keys: set[UUID] | None) -> list[dict]:
        return items if keys is None else [item for item in items if item["key"] in keys]

    async def _sort_taxonomy_items(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, items: list[dict], sort: schemas.TaxonomySort,
    ) -> list[dict]:
        counts = await self._repository.read_product_counts_by_taxonomy(db, kind)
        items = [{**item, "product_count": counts.get(item["key"], 0)} for item in items]
        items.sort(key=lambda item: (_fold_accents(item["name"]), item["key"]))
        if sort == "name_desc":
            items.sort(key=lambda item: _fold_accents(item["name"]), reverse=True)
        elif sort in ("count_asc", "count_desc"):
            items.sort(key=lambda item: item["product_count"], reverse=sort == "count_desc")
        return items

    @staticmethod
    def _filter_taxonomy_items(kind: schemas.TaxonomyKind, items: list[dict], query: schemas.TaxonomyListQuery) -> list[dict]:
        if query.availability != "all":
            with_products = query.availability == "with_products"
            items = [item for item in items if bool(item["product_count"]) == with_products]
        if kind == "collections" and query.home != "all":
            shown = query.home == "shown"
            items = [item for item in items if (item["home_order_no"] is not None) == shown]
        return items

    async def _taxonomy_panels(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, items: list[dict], query: schemas.TaxonomyListQuery,
    ) -> dict:
        items = self._filter_taxonomy_items(kind, items, query)
        selected_key = query.collection_key if kind == "collections" else query.category_key
        selected_position = next((position for position, item in enumerate(items) if item["key"] == selected_key), None)
        collection_context = {}
        if kind == "collections":
            requested = query.collection_page if selected_position is None else selected_position // _COLLECTION_PAGE_SIZE + 1
            collection_page, collection_pages, window = _pagination(len(items), requested, page_size=_COLLECTION_PAGE_SIZE)
            collection_context = {
                "home": query.home, "collection_page": collection_page, "collection_pages": collection_pages,
                "collection_total": len(items), "collection_start": window.start + 1 if items else 0,
                "collection_end": min(window.stop, len(items)),
            }
            selected = items[selected_position] if selected_position is not None else next(iter(items[window]), None)
            items = items[window]
        else:
            selected = items[selected_position] if selected_position is not None else next(iter(items), None)
        products, total = [], 0
        requested_page = query.page if selected_position is not None else 1
        page_size = 10
        if selected:
            products, total = await self._repository.read_products_by_taxonomy(
                db, kind, selected["key"], q=query.product_q, page=requested_page, limit=page_size,
                status=None if query.product_status == "all" else query.product_status.upper(),
            )
        page, pages, window = _pagination(total, requested_page, page_size=page_size)
        return {
            **collection_context, "items": items, "selected_item": selected,
            "selected_category": selected if kind == "categories" else None,
            "products": products, "product_total": total,
            "availability": query.availability, "product_q": query.product_q, "product_status": query.product_status,
            "page": page, "pages": pages, "page_start": window.start + 1 if total else 0,
            "page_end": min(window.stop, total),
        }

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2c, chuyển trạng thái chi tiết cũ sang hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    def get_taxonomy_detail(
        self, kind: schemas.TaxonomyKind, item_key: UUID, query: schemas.TaxonomyListQuery,
    ) -> schemas.TaxonomyListQuery:
        selection = "category_key" if kind == "categories" else "collection_key"
        return query.model_copy(update={selection: item_key, "q": "", "product_q": query.product_q or query.q})

    async def get_created_collection_query(self, key: UUID, query: schemas.TaxonomyListQuery) -> schemas.TaxonomyListQuery:
        query = query.model_copy(update={"collection_key": key, "collection_page": 1, "page": 1})
        try:
            async with self._read_session() as db:
                collections = await self._repository.read_collections_for_staff(db)
                items = await self._sort_taxonomy_items(db, "collections", collections, query.sort or "count_desc")
                matched = await self._collection_name_keys(db, query.q)
        except CatalogError:
            # The create has committed. Use a view that can show the new collection on reload.
            return query.model_copy(update={"q": "", "availability": "all", "home": "all"})

        created = next((item for item in items if item["key"] == key), None)
        if created is None:
            return query
        if matched is not None and key not in matched:
            query = query.model_copy(update={"q": ""})
            matched = None
        if query.availability != "all" and bool(created["product_count"]) != (query.availability == "with_products"):
            query = query.model_copy(update={"availability": "all"})
        if query.home != "all" and (created["home_order_no"] is not None) != (query.home == "shown"):
            query = query.model_copy(update={"home": "all"})
        filtered = self._filter_taxonomy_items("collections", self._match_collection_names(items, matched), query)
        position = next(position for position, item in enumerate(filtered) if item["key"] == key)
        return query.model_copy(update={"collection_page": position // _COLLECTION_PAGE_SIZE + 1})

    async def get_taxonomy_candidates(
        self, kind: schemas.TaxonomyKind, item_key: UUID, query: schemas.TaxonomyCandidatesQuery,
    ) -> dict:
        async with self._read_session() as db:
            item = await self._require_taxonomy_item(db, kind, item_key)
            items, _ = await self._repository.read_products_by_taxonomy(
                db, kind, item_key, q=query.q, candidates=True, category_key=query.category_key, limit=50,
                size_type=item.category_size_type if kind == "categories" else None,
            )
        return {"kind": kind, "items": items}

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, chuyển danh mục hoặc thêm sản phẩm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def add_taxonomy_products(
        self, kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.TaxonomyProductsForm,
    ) -> int:
        async with self._write_transaction() as db:
            if kind == "categories":
                await self._lock_category_sizes(db)
            item = await self._require_taxonomy_item(db, kind, item_key, key_share=kind == "collections")
            keys = await self._require_taxonomy_products(db, body)
            try:
                if kind == "categories":
                    added = await self._move_category_products(db, item_key, item.category_size_type, keys)
                else:
                    added = await self._repository.create_product_collections(db, item_key, keys)
            except IntegrityError as exc:
                if getattr(exc.orig, "sqlstate", None) == "23503":
                    raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404) from exc
                raise
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)
        return added

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2e, gỡ sản phẩm khỏi bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def remove_taxonomy_products(
        self, item_key: UUID, body: schemas.TaxonomyProductsRemoveForm,
    ) -> int:
        async with self._write_transaction() as db:
            await self._require_taxonomy_item(db, "collections", item_key, key_share=True)
            keys = await self._require_taxonomy_products(db, body)
            removed = await self._repository.delete_product_collections(db, item_key, keys)
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)
        return removed

    async def _require_taxonomy_products(
        self, db: AsyncSession, body: schemas.TaxonomyProductsForm | schemas.CollectionCreateForm,
    ) -> list[UUID]:
        keys = sorted(set(body.product_key))
        if await self._repository.read_a_product_count_by_keys(db, keys) != len(keys):
            raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404)
        return keys

    @asynccontextmanager
    async def _read_session(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self._open_session() as db:
                yield db
        except (SQLAlchemyError, OSError):
            _logger.exception("Catalog database read failed")
            raise CatalogError("Không tải được sản phẩm, vui lòng thử lại", 503) from None

    @asynccontextmanager
    async def _write_transaction(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self._open_session() as db:
                async with transaction(db):
                    yield db
        except IntegrityError:
            raise CatalogError(
                "Dữ liệu trùng hoặc đang được sử dụng; không có thay đổi nào được lưu.", 409,
            ) from None
        except (SQLAlchemyError, OSError):
            _logger.exception("Catalog database write failed")
            raise CatalogError("Không thể lưu dữ liệu, vui lòng thử lại.", 503) from None

    async def _require_taxonomy_item(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, item_key: UUID,
        *, lock: bool = False, key_share: bool = False,
    ):
        item = await self._repository.read_a_taxonomy(db, kind, item_key, lock=lock, key_share=key_share)
        if item is None:
            label = "danh mục" if kind == "categories" else "bộ sưu tập"
            raise CatalogError(f"Không tìm thấy {label}", 404)
        return item

    async def _require_unique_taxonomy_name(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, name: str, *, exclude_key: UUID | None = None,
    ) -> None:
        if await self._repository.read_a_taxonomy_by_name(db, kind, name, exclude_key=exclude_key) is not None:
            raise CatalogError("Tên đã tồn tại", 409)

    @asynccontextmanager
    async def _taxonomy_write(self, kind: schemas.TaxonomyKind, body: schemas.TaxonomyNameForm):
        _validate_taxonomy_name(body.name)
        image_url = None
        if kind == "collections" and isinstance(body, schemas.CollectionForm) and body.banner_image:
            image_url = await _store_banner(body.banner_image)
        try:
            async with self._write_transaction() as db:
                await self._repository.create_a_catalog_lock(db, f"catalog.name.{_TAXONOMY_TABLES[kind]}")
                yield db, image_url
        except BaseException:
            await _unlink_banner(image_url)
            raise

    async def _remove_unused_banner(self, image_url: str | None) -> None:
        if not image_url or not image_url.startswith(_BANNER_PREFIX):
            return
        try:
            async with self._read_session() as db:
                if await self._repository.read_a_collection_banner_exists(db, image_url):
                    return
        except CatalogError:
            _logger.warning("Could not check references before removing a collection banner")
            return
        await _unlink_banner(image_url)

    # UC-17 Quản lý danh mục và bộ sưu tập — Bước 3–5, tạo danh mục rỗng hoặc tạo bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def create_taxonomy(self, kind: schemas.TaxonomyKind, body: schemas.TaxonomyNameForm) -> UUID:
        if kind == "collections" and (not isinstance(body, schemas.CollectionForm) or body.banner_image is None):
            raise CatalogError("Vui lòng chọn ảnh banner")
        async with self._taxonomy_write(kind, body) as (db, image_url):
            await self._require_unique_taxonomy_name(db, kind, body.name)
            if kind == "categories":
                assert isinstance(body, schemas.CategoryCreateForm)
                key = await self._repository.create_a_category(db, body.name, body.size_type)
            else:
                assert isinstance(body, schemas.CollectionForm)
                keys = []
                if isinstance(body, schemas.CollectionCreateForm) and body.product_key:
                    keys = await self._require_taxonomy_products(db, body)
                key = await self._repository.create_a_collection(db, body.name, image_url, body.banner_description)
                if keys:
                    try:
                        await self._repository.create_product_collections(db, key, keys)
                    except IntegrityError as exc:
                        if getattr(exc.orig, "sqlstate", None) == "23503":
                            raise CatalogError("Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách", 404) from exc
                        raise
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)
        return key

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3a, kiểm tra loại size khi sửa danh mục hoặc cập nhật bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def rename_taxonomy(self, kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.TaxonomyNameForm) -> None:
        unused_image = None
        async with self._taxonomy_write(kind, body) as (db, image_url):
            item = await self._require_taxonomy_item(db, kind, item_key, lock=True)
            await self._require_unique_taxonomy_name(db, kind, body.name, exclude_key=item_key)
            if kind == "collections" and isinstance(body, schemas.CollectionForm):
                old_image = item.collection_banner_image_url
                description = item.collection_banner_description
                if "banner_description" in body.model_fields_set:
                    description = body.banner_description
                image_url = image_url or old_image
                await self._repository.update_a_collection(db, item, body.name, image_url, description)
                if old_image != image_url:
                    unused_image = old_image
            else:
                assert isinstance(body, schemas.CategoryEditForm)
                if item.category_size_type != body.size_type:
                    names = await self._repository.read_sizes_for_variants(db, category_key=item_key)
                    self._check_size_type(body.size_type, names, field="size_type")
                await self._repository.update_a_category(db, item, body.name, body.size_type)
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)
        await self._remove_unused_banner(unused_image)

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2b, khóa và lưu toàn bộ thứ tự trang chủ (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def set_collection_home_order(self, keys: list[UUID]) -> None:
        if len(keys) > 5 or len(keys) != len(set(keys)):
            raise CatalogError("Chỉ chọn tối đa 5 bộ sưu tập khác nhau")
        async with self._write_transaction() as db:
            await self._repository.create_a_catalog_lock(db, f"catalog.name.{_TAXONOMY_TABLES['collections']}")
            collections = await self._repository.read_collections_for_update(db, keys)
            by_key = {item.collection_key: item for item in collections}
            if any(key not in by_key for key in keys):
                raise CatalogError("Không tìm thấy bộ sưu tập đã chọn", 404)
            await self._repository.update_collections_home_order(db, collections, [by_key[key] for key in keys])
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)

    # UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3b, chặn xóa danh mục đang có sản phẩm hoặc xóa bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def delete_taxonomy(self, kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.ConfirmForm) -> None:
        unused_image = None
        async with self._write_transaction() as db:
            await self._repository.create_a_catalog_lock(db, f"catalog.name.{_TAXONOMY_TABLES[kind]}")
            item = await self._require_taxonomy_item(db, kind, item_key, lock=True)
            if kind == "collections":
                unused_image = item.collection_banner_image_url
            else:
                counts = await self._repository.read_product_counts_by_taxonomy(db, kind)
                if counts.get(item_key, 0):
                    raise CatalogError("Chỉ có thể xóa danh mục không có sản phẩm", 409)
            await self._repository.delete_a_taxonomy(db, kind, item_key)
        await cache.invalidate(cache.TAXA, cache.PRODUCTS)
        await self._remove_unused_banner(unused_image)

    async def _require_product(
        self, db: AsyncSession, product_key: UUID, *, lock: bool = False,
    ) -> models.Product:
        product = await self._repository.read_a_product_by_key(db, product_key, lock=lock)
        if product is None:
            raise CatalogError("Không tìm thấy sản phẩm", 404)
        return product

    async def _require_editable(
        self, db: AsyncSession, product_key: UUID, *, variants: list[dict] | None = None,
    ) -> None:
        if variants is None:
            variants = await self._repository.read_variants_by_product_key(db, product_key)
        if await inventory.has_confirmed_receipt(db, [row["variant_key"] for row in variants]):
            raise CatalogError("Sản phẩm đã nhập kho. Bạn có thể sửa mô tả, danh mục, giá bán và trạng thái bán.", 409)

    async def get_inventory_variants(
        self, db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False,
    ) -> list[dict]:
        return await self._repository.read_variants_for_inventory(db, variant_keys, lock=lock)

    async def list_inventory_variants(
        self, db: AsyncSession, *, q: str = "", category_key: UUID | None = None,
        offset: int = 0, limit: int | None = 20, sort: str = "name_asc", max_quantity: int | None = None,
    ) -> tuple[list[dict], int]:
        return await self._repository.read_variants_for_inventory_page(
            db, q=q, category_key=category_key, offset=offset, limit=limit, sort=sort, max_quantity=max_quantity,
        )

    async def inventory_categories(self, db: AsyncSession) -> list[dict]:
        return await self._repository.read_categories_for_inventory(db)

    # UC-14 Quản lý sản phẩm — Bước 2–3, mở form tạo sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
    async def get_new_product_page(self) -> dict:
        async with self._read_session() as db:
            taxa = {
                "genders": await self._repository.read_taxonomies(db, "genders"),
                "categories": await self._repository.read_taxonomies(db, "categories"),
            }
            return {"taxa": taxa, "product": None, "locked": False, "sizes": (), "size_type": None}

    # UC-14 Quản lý sản phẩm — Bước 3, tải khối size và giá theo danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
    async def get_product_size_options(self, category_key: UUID | None) -> dict:
        if category_key is None:
            return {"sizes": (), "size_type": None}
        async with self._read_session() as db:
            category = await self._require_taxonomy_item(db, "categories", category_key)
            return {
                "sizes": await self.allowed_sizes(db, category.category_size_type),
                "size_type": category.category_size_type,
            }

    # UC-14 Quản lý sản phẩm — Luồng 2a, mở trang sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
    async def get_product_editor(self, product_key: UUID) -> dict:
        async with self._read_session() as db:
            product = await self._require_product(db, product_key)
            variants = await self._repository.read_variants_by_product_key(db, product_key)
            category = await self._require_taxonomy_item(db, "categories", product.product_category_key)
            taxa = await self._taxonomies(db)
            sizes = await self.allowed_sizes(db, category.category_size_type)
            prices = {variant["variant_size_key"]: variant["variant_sell_price"] for variant in variants}
            taxa["sizes"] = [
                {"key": key, "name": name, "existing": key in prices, "price": prices.get(key)}
                for key, name in sizes.items()
            ]
            collections = await self._repository.read_products_taxonomies(db, "collections", [product_key])
            return {
                "product": product,
                "variants": variants,
                "gallery": await self._repository.read_galleries(db, product_key),
                "taxa": taxa,
                "product_collections": collections.get(product_key, []),
                "locked": await inventory.has_confirmed_receipt(db, [row["variant_key"] for row in variants]),
            }

    async def _lock_unique_product_name(
        self, db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
    ) -> None:
        await self._repository.create_a_catalog_lock(db, "catalog.name.product")
        if await self._repository.read_a_product_by_name(db, name, exclude_key=exclude_key) is not None:
            message = "Tên sản phẩm đã tồn tại"
            raise CatalogError(message, 409, errors={"name": message})

    # UC-14 Quản lý sản phẩm — Bước 4–6, tạo sản phẩm, biến thể có giá theo size và bộ ảnh (specs/use-cases/catalog/UC-14-manage-products.md)
    async def create_product(self, body: schemas.ProductCreate) -> UUID:
        images = await gallery_storage.validate_images(body.gallery_image)
        async with self._gallery_transaction() as (db, attempted):
            await self._lock_category_sizes(db)
            category = await self._require_taxonomy_item(db, "categories", body.category_key)
            sizes = await self.allowed_sizes(db, category.category_size_type)
            selected = set(body.size_key)
            if category.category_size_type == "FREE" and not selected:
                if len(sizes) != 1:
                    raise CatalogError("Thiếu size của danh mục", 409)
                selected = set(sizes)
            await self._validate_selected_sizes(db, sizes, selected)
            prices = {
                key: price for key, price in body.sell_prices.items() if key in selected and price is not None
            }
            if missing_prices := selected - prices.keys():
                raise CatalogError(
                    "Vui lòng nhập giá bán cho các size đã chọn",
                    errors={f"sell_price_{key}": "Giá bán là bắt buộc" for key in missing_prices},
                )
            await self._lock_unique_product_name(db, body.name)
            code = await self._repository.read_a_product_next_code(db)
            if code > 9999:
                raise CatalogError("Đã hết dải mã sản phẩm", 409)
            product_id = f"SP-{code:04d}"
            product_key = await self._repository.create_a_product(
                db,
                models.Product(
                    product_id=product_id,
                    product_name=body.name,
                    product_description=body.description,
                    product_gender_key=body.gender_key,
                    product_category_key=body.category_key,
                ),
            )
            await self._insert_variants(db, product_key, product_id, sizes, selected, prices)
            urls = await gallery_storage.upload_images(product_id, images, attempted)
            if urls:
                await self._repository.update_galleries(
                    db, product_key, [(None, order, url) for order, url in enumerate(urls, 1)],
                )
        await cache.invalidate(cache.PRODUCTS)
        return product_key

    # UC-14 Quản lý sản phẩm — Luồng 2a và E10, sửa thông tin sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
    async def update_product(self, product_key: UUID, body: schemas.ProductUpdate) -> UUID:
        async with self._write_transaction() as db:
            await self._lock_category_sizes(db)
            product = await self._require_product(db, product_key, lock=True)
            changed = body.name != product.product_name or body.gender_key != product.product_gender_key
            changes = {"product_description": body.description}
            if changed:
                await self._require_editable(db, product_key)
                await self._lock_unique_product_name(db, body.name, exclude_key=product_key)
                changes.update(
                    product_name=body.name,
                    product_gender_key=body.gender_key,
                )
            if body.category_key != product.product_category_key:
                category = await self._require_taxonomy_item(db, "categories", body.category_key)
                names = await self._repository.read_sizes_for_variants(db, product_keys=[product_key])
                self._check_size_type(category.category_size_type, names, field="category_key")
                changes["product_category_key"] = body.category_key
            product.sqlmodel_update(changes)
            await self._repository.update_a_product(db, product)
        await cache.invalidate(cache.PRODUCTS)
        return product_key

    # UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
    async def change_product_status(self, product_key: UUID, body: schemas.ProductStatusForm) -> None:
        async with self._write_transaction() as db:
            product = await self._require_product(db, product_key, lock=True)
            product.sqlmodel_update({"product_status": body.status})
            await self._repository.update_a_product(db, product)
        await cache.invalidate(cache.PRODUCTS, cache.TAXA)

    @asynccontextmanager
    async def _gallery_transaction(self) -> AsyncIterator[tuple[AsyncSession, dict[str, str]]]:
        attempted: dict[str, str] = {}
        try:
            async with self._write_transaction() as db:
                yield db, attempted
        except (Exception, asyncio.CancelledError):
            # Một lỗi commit có thể đến sau khi PostgreSQL đã lưu giao dịch.
            await self._remove_unused_gallery_images(attempted)
            raise

    async def _remove_unused_gallery_images(self, candidates: Mapping[str, str | None]) -> None:
        managed = {url: write_id for url, write_id in candidates.items() if gallery_storage.is_managed_url(url)}
        if not managed:
            return
        try:
            async with self._read_session() as db:
                referenced = await self._repository.read_galleries_referenced_urls(db, managed)
        except CatalogError:
            _logger.warning("Chưa xác minh được tham chiếu của %d ảnh Gallery trên R2", len(managed))
            return
        for url in managed.keys() - referenced:
            await gallery_storage.delete_owned_image(url, managed[url])

    # UC-14 Quản lý sản phẩm — Luồng 2d, cập nhật bộ ảnh và xếp chung ảnh đã lưu với ảnh mới (specs/use-cases/catalog/UC-14-manage-products.md)
    async def replace_gallery(self, product_key: UUID, body: schemas.GalleryForm) -> None:
        uploads = await gallery_storage.validate_images(body.gallery_image)
        async with self._gallery_transaction() as (db, attempted):
            product = await self._require_product(db, product_key, lock=True)
            await self._require_editable(db, product_key)
            current = {
                image.gallery_key: image.gallery_url
                for image in await self._repository.read_galleries(db, product_key)
            }
            if not set(body.gallery_key).issubset(current):
                raise CatalogError("Ảnh không thuộc sản phẩm hoặc đã được thay đổi. Vui lòng tải lại.")
            if product.product_status == "ACTIVE" and current and not (body.gallery_key or uploads):
                raise CatalogError("Không thể xóa ảnh cuối cùng khi đang bán", 409)

            uploaded = await gallery_storage.upload_images(product.product_id, uploads, attempted)
            ordered_images: list[tuple[int, UUID | None, str]] = [
                (order, key, current[key]) for order, key in zip(body.order_no, body.gallery_key, strict=True)
            ]
            next_order = max(body.order_no, default=0) + 1
            upload_orders = body.upload_order_no or range(next_order, next_order + len(uploaded))
            ordered_images.extend((order, None, url) for order, url in zip(upload_orders, uploaded, strict=True))
            ordered_images.sort(key=lambda image: image[0])
            await self._repository.update_galleries(
                db, product_key, [(key, order, url) for order, (_, key, url) in enumerate(ordered_images, 1)],
            )
        await cache.invalidate(cache.PRODUCTS)
        removed = set(current.values()) - {url for _, _, url in ordered_images}
        await self._remove_unused_gallery_images(dict.fromkeys(removed))

    # UC-15 Quản lý biến thể theo size — Main Flow, 5a, 5b, E1, E7; giá theo UC-16 E1 (specs/use-cases/catalog/UC-15-manage-variants.md)
    async def create_variants(self, product_key: UUID, submission: schemas.VariantBatchSubmission) -> tuple[int, int, int]:
        selected = set(submission.size_key)
        async with self._write_transaction() as db:
            if selected:
                await self._lock_category_sizes(db)
            product = await self._require_product(db, product_key, lock=True)
            variants = await self._repository.read_variants_by_product_key(db, product_key)
            current = {variant["variant_size_key"]: variant for variant in variants}
            sizes = {}
            if selected:
                category = await self._require_taxonomy_item(db, "categories", product.product_category_key)
                sizes = await self.allowed_sizes(db, category.category_size_type)
                await self._validate_selected_sizes(db, sizes, selected)
            new_sizes = selected - current.keys()
            skipped = len(selected) - len(new_sizes)
            body = schemas.VariantBatchForm.model_validate({
                "size_key": submission.size_key,
                "sell_prices": {
                    str(key): price for key, price in submission.sell_prices.items() if key in selected or key in current
                },
            })
            new_prices = {key: price for key, price in body.sell_prices.items() if key in new_sizes and price is not None}
            errors = {f"sell_price_{key}": "Giá bán là bắt buộc" for key in new_sizes - new_prices.keys()}
            changed: dict[UUID, int] = {}
            for key, price in body.sell_prices.items():
                if key not in current:
                    continue
                variant = current[key]
                current_price = variant["variant_sell_price"]
                if price is None and current_price is not None:
                    errors[f"sell_price_{key}"] = "Giá bán không được để trống"
                elif price is not None and price != current_price:
                    changed[variant["variant_key"]] = price
            if errors:
                raise CatalogError("Vui lòng kiểm tra lại giá bán", errors=errors)
            if not new_sizes and not changed:
                if not selected:
                    message = "Vui lòng chọn ít nhất một size hoặc sửa giá"
                    raise CatalogError(message, errors={"size_key": message})
                return 0, skipped, 0
            if new_sizes:
                await self._require_editable(db, product_key, variants=variants)
                await self._insert_variants(db, product_key, product.product_id, sizes, new_sizes, new_prices)
            if changed:
                await self._repository.update_variants_prices(db, changed)
        await cache.invalidate(cache.PRODUCTS)
        return len(new_sizes), skipped, len(changed)

    async def _lock_category_sizes(self, db: AsyncSession) -> None:
        # Dùng cùng khóa với tạo/sửa/xóa danh mục để kiểm tra C4 và ghi trong một giao dịch.
        await self._repository.create_a_catalog_lock(db, f"catalog.name.{_TAXONOMY_TABLES['categories']}")

    async def allowed_sizes(self, db: AsyncSession, size_type: schemas.SizeType) -> dict[UUID, str]:
        names = SIZES_BY_TYPE[size_type]
        sizes = await self._repository.read_sizes_by_name(db, names)
        keys_by_name = {name: key for key, name in sizes.items()}
        return {keys_by_name[name]: name for name in names if name in keys_by_name}

    @staticmethod
    def _check_size_type(size_type: schemas.SizeType, names: set[str], *, field: str) -> None:
        if not names.issubset(SIZES_BY_TYPE[size_type]):
            message = "Size của biến thể không thuộc loại size của danh mục"
            raise CatalogError(message, 409, errors={field: message})

    async def _validate_selected_sizes(
        self, db: AsyncSession, sizes: dict[UUID, str], selected: set[UUID],
    ) -> None:
        if not selected:
            message = "Vui lòng chọn ít nhất một size"
            raise CatalogError(message, errors={"size_key": message})
        if selected.issubset(sizes):
            return
        known = {size["key"] for size in await self._repository.read_taxonomies(db, "sizes")}
        if not selected.issubset(known):
            raise CatalogError("Vui lòng kiểm tra lại danh sách size", 404)
        message = "Size đã chọn không thuộc loại size của danh mục"
        raise CatalogError(message, errors={"size_key": message})

    async def _move_category_products(
        self, db: AsyncSession, category_key: UUID, size_type: schemas.SizeType, keys: list[UUID],
    ) -> int:
        source_size_types = await self._repository.read_categories_size_types(db, keys)
        if source_size_types - {size_type}:
            message = "Chỉ chuyển được sản phẩm thuộc danh mục cùng loại size"
            raise CatalogError(message, 409, errors={"product_key": message})
        names = await self._repository.read_sizes_for_variants(db, product_keys=keys)
        self._check_size_type(size_type, names, field="product_key")
        return await self._repository.update_products_category(db, category_key, keys)

    async def _insert_variants(
        self, db: AsyncSession, product_key: UUID, product_id: str, sizes: dict[UUID, str], selected: set[UUID],
        prices: Mapping[UUID, int],
    ) -> None:
        variants = []
        for size_key in sorted(selected):
            # Bỏ dấu, viết hoa, chỉ giữ A-Z0-9: "Free size" -> "FREESIZE" (UC-15, dev chốt 10/12/2026).
            size_code = re.sub(r"[^A-Z0-9]", "", _fold_accents(sizes[size_key]).upper())
            sku = f"{product_id}-{size_code}"
            variants.append(models.Variant(
                variant_id=sku, variant_product_key=product_key, variant_size_key=size_key,
                variant_sell_price=prices[size_key],
            ))
        variant_ids = [variant.variant_id for variant in variants]
        seen = await self._repository.read_variants_existing_ids(db, variant_ids)
        for sku in variant_ids:
            if sku in seen or len(sku) > 60 or not re.fullmatch(r"SP-[0-9]{4}-[A-Z0-9]+", sku):
                raise CatalogError(
                    f"Mã SKU sinh ra ({sku}) đã tồn tại, không hợp lệ hoặc vượt quá độ dài tối đa "
                    "60 ký tự. Vui lòng kiểm tra lại danh sách size.",
                    409,
                )
            seen.add(sku)
        await self._repository.create_variants(db, variants)

def _home_card(product_id, name, image, price, max_price, percent, out_of_stock, quick_add) -> schemas.HomeProductCard:
    return schemas.HomeProductCard(
        product_id=product_id,
        name=name,
        image_url=image or "/static/images/products/placeholder.svg",
        price=price,
        max_price=max_price,
        max_sale_price=discounted_price(max_price, percent) if percent is not None else None,
        sale_price=discounted_price(price, percent) if percent is not None else None,
        discount_percent=percent,
        colors=(),
        out_of_stock=out_of_stock,
        detail_url=f"/products/{product_id}",
        quick_add=() if out_of_stock else quick_add,
    )


def _listing_card(row: cache.Product) -> schemas.HomeProductCard:
    return _home_card(
        row.product_id, row.product_name, row.image, row.min_price, row.max_price,
        row.discount_percent, row.out_of_stock, _card_quick_add(row),
    )


def _card_quick_add(product: cache.Product) -> tuple[schemas.QuickAddOption, ...]:
    if product.out_of_stock:
        return ()
    single = len(product.variants) == 1
    return tuple(
        schemas.QuickAddOption(
            variant_key=variant.variant_key, label=None if single else variant.size_name, in_stock=variant.in_stock,
        )
        for variant in product.variants
    )


def _quick_add_by_id(
    products: list[cache.Product], product_ids: set[str],
) -> dict[str, tuple[schemas.QuickAddOption, ...]]:
    return {row.product_id: _card_quick_add(row) for row in products if row.product_id in product_ids}


def _fold_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    return "".join(char for char in normalized if not unicodedata.combining(char))


def _match_taxa(taxa, names):
    def normalize(name: str) -> str:
        return re.sub(r"\s+", " ", name.strip(" ")).lower()

    normalized = {normalize(name) for name in names}
    return [item for item in taxa if normalize(item["name"]) in normalized]


def _card_price(card: schemas.HomeProductCard) -> int:
    return card.sale_price if card.sale_price is not None else card.price


def _effective_price(row: cache.Product) -> int:
    if row.discount_percent is None:
        return row.min_price
    return discounted_price(row.min_price, row.discount_percent)


def _sort_products(products: Iterable[cache.Product], sort: str) -> list[cache.Product]:
    ordered = sorted(products, key=lambda row: row.product_id)
    if sort == "newest":
        ordered.sort(key=lambda row: row.product_created_at, reverse=True)
    elif sort in ("price_asc", "price_desc"):
        ordered.sort(key=_effective_price, reverse=sort == "price_desc")
    else:
        ordered.sort(key=lambda row: _fold_accents(row.product_name), reverse=sort == "name_desc")
    ordered.sort(key=lambda row: row.out_of_stock)
    return ordered


def _filter_products(products: list[cache.Product], filters: dict) -> list[cache.Product]:
    keyword = _fold_accents(filters.get("q", ""))
    category = filters.get("category_key")
    categories = set(filters.get("category_keys", ()))
    gender = filters.get("gender_key")
    size = filters.get("size_key")
    collections = set(filters.get("collection_keys", ()))

    matched = []
    for row in products:
        category_keys = {item.key for item in row.categories}
        if (category and category not in category_keys) or (categories and categories.isdisjoint(category_keys)):
            continue
        if (
            (not gender or row.gender.key == gender)
            and (not size or size in row.size_keys)
            and (not collections or any(item.key in collections for item in row.collections))
            and (not keyword or keyword in _fold_accents(row.product_name)
                 or keyword in _fold_accents(row.product_description or ""))
        ):
            matched.append(row)
    return _sort_products(matched, filters["sort"])


def _banner_extension(data: bytes) -> str:
    if len(data) > _MAX_BANNER_BYTES:
        raise CatalogError("Ảnh banner tối đa 5 MB")
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    raise CatalogError("Ảnh banner phải là JPEG, PNG hoặc WebP")


def _write_banner(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    target = path.open("xb")
    try:
        with target:
            target.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


async def _store_banner(upload: UploadFile) -> str:
    data = await upload.read(_MAX_BANNER_BYTES + 1)
    extension = _banner_extension(data)
    filename = f"{uuid4()}.{extension}"
    image_url = _BANNER_PREFIX + filename
    write = asyncio.create_task(asyncio.to_thread(_write_banner, _BANNER_DIR / filename, data))
    try:
        await asyncio.shield(write)
    except asyncio.CancelledError:
        try:
            await write
        except OSError:
            _logger.exception("Could not write collection banner")
        else:
            await _unlink_banner(image_url)
        raise
    except OSError:
        _logger.exception("Could not write collection banner")
        raise CatalogError("Không thể lưu ảnh banner, vui lòng thử lại", 503) from None
    return image_url


async def _unlink_banner(image_url: str | None) -> None:
    if not image_url or not image_url.startswith(_BANNER_PREFIX):
        return
    filename = image_url.removeprefix(_BANNER_PREFIX)
    if not _BANNER_FILENAME.fullmatch(filename):
        return
    try:
        await asyncio.to_thread((_BANNER_DIR / filename).unlink, missing_ok=True)
    except OSError:
        _logger.exception("Could not remove collection banner %s", filename)


def _validate_taxonomy_name(name: str) -> None:
    if len(name) > 255:
        raise CatalogError("Tên vượt quá độ dài cho phép")


def _pagination(total: int, requested_page: int, *, page_size: int) -> tuple[int, int, slice]:
    pages = (total + page_size - 1) // page_size
    page = min(requested_page, pages) if pages else 1
    return page, pages, slice((page - 1) * page_size, page * page_size)

def _accessory_size_guide(
    kind: str, label: str, name: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    if kind == "fins":
        return size_data.FIN_GUIDE.model_copy(update={"title": label})

    if kind == "shoes":
        sizes = {variant.size for variant in variants}
        return size_data.SHOE_GUIDE.model_copy(update={
            "title": "Water Shoe",
            "rows": tuple(row for row in size_data.SHOE_ROWS if row[0] in sizes),
        })

    intro, measure = size_data.ACCESSORY_SIZE_NOTES[kind]
    heading = "Cách chọn"
    note = size_data.ACCESSORY_SELECTION_NOTES[kind]
    if kind == "dimensions":
        dimensions = re.search(r"\b(\d+)\s*[x×]\s*(\d+)\b", name, re.IGNORECASE | re.ASCII)
        if dimensions:
            heading = "Kích thước"
            note = f"{dimensions[1]} × {dimensions[2]}"
    return SizeGuide(
        title=label,
        intro=intro,
        columns=("Kích cỡ", heading),
        rows=tuple((variant.size, note) for variant in variants),
        measure_label="Cách chọn:" if kind == "pads" else "Cách đo:",
        measure=measure,
    )


def _apparel_size_guide(gender: str, variants: tuple[ProductVariant, ...]) -> SizeGuide:
    guide = size_data.APPAREL_GUIDES.get(gender, size_data.WOMENS_GUIDE)

    # XXL và 2XL cùng một nhãn quy đổi; không suy diễn số đo cho size chưa có nguồn.
    def normalize(size: str) -> str:
        name = size.upper()
        return "2XL" if name == "XXL" else name

    available = {normalize(variant.size): variant.size for variant in variants}
    covered = {normalize(row[0]) for row in guide.rows}
    missing = tuple(
        (size, "Chưa có số đo tham khảo. Vui lòng liên hệ SOBIE để được tư vấn.")
        for key, size in available.items() if key not in covered
    )
    reference = tuple(
        (available.get(normalize(size), size), *measurements) for size, *measurements in guide.rows
    )
    return guide.model_copy(update={"rows": missing + reference})


async def invoice_variant_details(db, variant_keys):
    """Lấy thông tin catalog cần chụp vào hóa đơn cho các dòng đơn."""
    return await repository.read_variants_for_invoice(db, variant_keys)


async def get_stock(db: AsyncSession, variant_keys: Iterable[UUID]) -> dict[UUID, int]:
    return await repository.read_variants_stock(db, variant_keys)


async def lock_stock(
    db: AsyncSession, variant_keys: Iterable[UUID], *, mode: Literal["share", "update"],
) -> dict[UUID, dict]:
    return await repository.read_variants_stock_for_update(db, variant_keys, mode=mode)


async def deduct_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> None:
    await repository.update_a_variant_deduct_stock(db, variant_key, quantity)


async def restore_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> bool:
    return await repository.update_a_variant_restore_stock(db, variant_key, quantity)


async def get_cost_price(db: AsyncSession, variant_key: UUID) -> Decimal:
    return await repository.read_a_variant_cost_price(db, variant_key)


async def set_stock(
    db: AsyncSession, variant_key: UUID, *, quantity: int, cost_price: int | Decimal,
) -> None:
    await repository.update_a_variant_stock(db, variant_key, quantity=quantity, cost_price=cost_price)


async def active_product_key(db, product_id: str):
    """Trả khóa sản phẩm đang bán cho promotion; catalog vẫn sở hữu truy vấn."""
    return await repository.read_a_product_active_key(db, product_id)


async def active_products_for_promotion(db):
    """Return only active products available for a new product promotion."""
    return await repository.read_products_for_promotion(db)


async def product_ids_by_keys(db, product_keys):
    return await repository.read_products_ids_by_keys(db, product_keys)


async def search_staff_products(db: AsyncSession, q: str, limit: int) -> tuple[list[dict], int]:
    return await CatalogRepository().read_products_for_staff(db, q, limit)
