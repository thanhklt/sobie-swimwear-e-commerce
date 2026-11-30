"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Facade cung cấp cho module khác:
- Lấy thông tin biến thể và khả năng bán cho shopping, ordering, reporting.
- Lấy ảnh đại diện của sản phẩm cho reporting.
- Kiểm tra sản phẩm / biến thể đang bán.
"""

import logging
import re
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.transaction import transaction
from app.modules.catalog import models, repository, schemas
from app.modules.catalog.accessory_groups import ACCESSORY_GROUPS, AccessoryGroup
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import (
    AccessoryEditorial,
    CatalogGroup,
    CatalogProductCard,
    CatalogVersionCache,
    HomePage,
    ProductDetail,
    ProductLink,
    ProductVariant,
    SizeGuide,
    VariantSummary,
)
from app.modules.inventory.service import get_stock

_UNAVAILABLE = "Chưa hỗ trợ trong phạm vi demo: cần service inventory/ordering/promotion để kiểm tra ràng buộc."
NOTICE = "Demo catalog: chưa tích hợp tồn kho, khuyến mãi, bán chạy, giỏ hàng và yêu thích."
_logger = logging.getLogger(__name__)

_TAXONOMY_TABLES = {
    "categories": "category",
    "collections": "collection",
    "genders": "gender",
    "sizes": "size",
}
_STOREFRONT_FILTERS = {"gender_key": "genders", "size_key": "sizes", "collection_key": "collections"}

_APPAREL_FEATURES = (
    (("tay dài",), "Tay dài"),
    (("tay ngắn",), "Tay ngắn"),
    (("sát nách",), "Sát nách"),
    (("khóa kéo", "khoá kéo"), "Khóa kéo"),
    (("xỏ ngón",), "Tay áo xỏ ngón"),
    (("liền thân", "monokini"), "Kiểu liền thân"),
    (("2 mảnh", "hai mảnh"), "Kiểu hai mảnh"),
)


# Dữ liệu bảng size và nội dung phụ kiện dùng khi render trang, kể cả khi tắt JavaScript.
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
_ACCESSORY_SIZE_NOTES = {
    "head": (
        "Đối chiếu vòng đầu khi kích cỡ ghi theo cm.",
        "Quấn thước ngang trán, vòng qua phần rộng nhất của đầu, rồi đọc số đo.",
    ),
    "shoes": (
        "Đo chiều dài bàn chân (cm) từ gót đến đầu ngón dài nhất. Nên đo vào buổi chiều. Mẫu dùng được cho cả nam và nữ.",
        "Đặt bàn chân lên mặt phẳng, giữ bàn chân ở tư thế tự nhiên và đo từ gót đến đầu ngón dài nhất.",
    ),
    "dimensions": (
        "Đối chiếu kích cỡ và kích thước công bố của mẫu.",
        "Trải sản phẩm phẳng trước khi đo chiều ngang và chiều dọc.",
    ),
    "bag": (
        "Kích cỡ tương ứng với mẫu túi đang xem.",
        "Trải túi phẳng để kiểm tra chiều ngang và chiều cao, rồi đối chiếu với đồ cần mang.",
    ),
    "pads": (
        "Kích cỡ và lựa chọn của mẫu được liệt kê bên dưới.",
        "Đối chiếu hình dáng và kích thước ngăn mút trên áo bơi.",
    ),
}
_ACCESSORY_SELECTION_NOTES = {
    "head": "Thử độ ôm quanh đầu; chọn mẫu theo nhóm người dùng và lượng tóc.",
    "dimensions": "Đối chiếu kích thước trên nhãn với nhu cầu sử dụng.",
    "bag": "Đối chiếu kích thước túi với lượng đồ cần mang.",
    "pads": "Đối chiếu dáng miếng mút với ngăn chứa mút trên áo bơi.",
}

_SHOE_ROWS = (
    ("36", "22.0 – 23.0 cm", "Trẻ em lớn / Nữ chân nhỏ"),
    ("38", "23.5 – 24.0 cm", "Nữ (Women)"),
    ("40", "24.5 – 25.5 cm", "Nữ / Nam chân nhỏ"),
    ("42", "26.0 – 27.0 cm", "Nam (Men)"),
    ("44", "27.5 – 28.0 cm", "Nam (Men)"),
)

_FIN_ROWS = (
    ("XS", "35–36", "210", "278.5"),
    ("S", "37–38.5", "220–230", "305.2"),
    ("M", "39–41", "230–240", "321"),
    ("L", "41–43", "250", "338"),
)

_WOMENS_WATERSPORT_ROWS = (
    ("S", "78–85", "60–67", "85–92", "155–160", "40–45"),
    ("M", "86–90", "68–72", "92–96", ">160", "46–52"),
    ("L", "90–94", "73–78", "96–100", ">160", "53–58"),
    ("XL", "94–98", "79–84", "100–105", ">160", "59–64"),
    ("2XL", "98–101", "84–88", "105–110", ">160", "65–70"),
)

# Bảng tham khảo SOBIE Watersport Nam, nguồn /products/ao-boi-nam-black.
_MENS_WATERSPORT_ROWS = (
    ("S", "60–65", "163–168", "90–94", "75–79"),
    ("M", "65–70", "168–173", "95–99", "80–85"),
    ("L", "70–75", "173–178", "99–102", "85–90"),
    ("XL", "75–80", "179–183", "103–107", "90–95"),
)

# Nguồn SOBIE: Sea Zale, Sea Mako BABY, Sibling Alan và Warmy Pink.
_KIDS_WATERSPORT_ROWS = (
    ("S", "95–105", "15–18"),
    ("M", "100–110", "18–21"),
    ("L", "110–120", "22–25"),
    ("XL", "121–130", "26–30"),
    ("2XL", "130–132", "28–32"),
)

_BABY_WATERSPORT_ROWS = (
    ("S (2Y)", "72–82", "8–10"),
    ("M (3Y)", "82–90", "10–12"),
    ("L (4Y)", "88–98", "12–14"),
    ("XL (5Y)", "98–105", "14–16"),
)

_TEEN_WATERSPORT_ROWS = (
    ("2XL", "132–140", "28–32"),
    ("3XL", "140–155", "32–38"),
    ("4XL", "155–160", "38–42"),
)

_KIDS_WETSUIT_ROWS = (
    ("S", "95–105", "15–17"),
    ("M", "100–110", "18–21"),
    ("L", "110–120", "22–25"),
    ("XL", "121–130", "26–30"),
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

    async def get_products_by_keys(self, db: AsyncSession, product_keys: Iterable[UUID]):
        return await self._repository.find_products_by_keys(db, product_keys)

    async def get_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
        return await self._repository.find_product_key(db, product_id, include_inactive=include_inactive)

    # UC-34 — Khóa sản phẩm cha trước rồi khóa biến thể trong transaction xác nhận phiếu.
    async def lock_products_and_variants(self, db: AsyncSession, variant_keys: set[UUID]) -> None:
        if await self._repository.lock_products_and_variants(db, variant_keys) != variant_keys:
            raise ValueError("Có biến thể trong phiếu nhập không còn tồn tại.")

    # UC-18–UC-20 — Tra thông tin biến thể và giá bán hiện tại cho giỏ hàng và đặt hàng.
    # UC-37 Xem dashboard — AC-3, AC-4 và AC-6 (specs/use-cases/reporting/UC-37-view-dashboard.md)
    async def get_variants(
        self, db: AsyncSession, variant_keys: set[UUID]
    ) -> dict[UUID, VariantSummary]:
        """Tra cứu theo ID, bao gồm biến thể đã ngừng bán."""
        if not variant_keys:
            return {}
        return await self._repository.get_variants(db, variant_keys)

    # UC-37 AC-3 và AC-4 — Tra ảnh đại diện cho sản phẩm bán chạy và các SKU tồn thấp.
    async def get_product_thumbnails(
        self, db: AsyncSession, product_codes: set[str]
    ) -> dict[str, str]:
        if not product_codes:
            return {}
        return await self._repository.get_product_thumbnails(db, product_codes)

    # UC-09 Xem trang chủ — Tạo liên kết ô Đồ bơi (specs/use-cases/catalog/UC-09-view-home-page.md)
    async def get_home_page(self) -> HomePage:
        try:
            async with self._open_session() as db:
                genders = await self._repository.list_taxonomy(db, "genders")
        except (SQLAlchemyError, OSError):
            _logger.exception("Catalog gender lookup failed for home page")
            genders = []

        gender_keys = {row["name"]: row["key"] for row in genders}
        categories = []
        for tile in HOME_PAGE.categories:
            if tile.gender_name is not None:
                gender_key = gender_keys.get(tile.gender_name)
                params = {"gender_key": str(gender_key)} if gender_key is not None else {}
                params["exclude_accessories"] = "true"
                tile = replace(tile, url=f"/api/v1/catalog/search?{urlencode(params)}")
            categories.append(tile)
        return replace(HOME_PAGE, categories=tuple(categories))

    async def get_navigation_groups(self) -> tuple[CatalogGroup, ...]:
        async with self._open_session() as db:
            return tuple(
                CatalogGroup(row.group_key, row.name, row.kind)
                for row in await self._repository.list_navigation_groups(db)
            )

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
            traits = ()
            accessory_editorial = None
            size_guide = None
            if product.category_name == "Phụ kiện":
                accessories = tuple(
                    ProductLink(row.product_id, row.product_name)
                    for row in await self._repository.list_accessories(db)
                )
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
                size_guide = _apparel_size_guide(product.category_name, product.product_name, product.gender_name, variants)
            related = await self._repository.list_related_products(
                db, product.product_key, category_key=product.category_key, gender_key=product.product_gender_key,
            )
            return ProductDetail(
                key=product.product_key,
                product_id=product.product_id,
                name=product.product_name,
                description=product.product_description,
                category_key=product.category_key,
                category=product.category_name,
                gender=product.gender_name,
                traits=traits,
                images=images,
                variants=variants,
                minimum_price=min(prices, default=None),
                maximum_price=max(prices, default=None),
                accessories=accessories,
                related=_product_cards(related),
                size_guide=size_guide,
                accessory_editorial=accessory_editorial,
            )

    # UC-10 Xem sản phẩm theo danh mục — Lọc, sắp xếp và phân trang (specs/use-cases/catalog/UC-10-browse-category.md)
    async def list_category_products(self, category_key: UUID, query: schemas.ProductListQuery) -> dict:
        return await self._list_storefront_products(query, listing_mode="category", category_key=category_key)

    # UC-10 Xem sản phẩm theo danh mục — Lọc, sắp xếp và phân trang bộ sưu tập (specs/use-cases/catalog/UC-10-browse-category.md)
    async def list_collection_products(self, collection_key: UUID, query: schemas.CollectionProductListQuery) -> dict:
        return await self._list_storefront_products(query, listing_mode="collection", collection_key=collection_key)

    # UC-10 Xem sản phẩm theo danh mục — Lọc theo nhóm phụ kiện, sắp xếp và phân trang (specs/use-cases/catalog/UC-10-browse-category.md)
    async def list_accessories(self, query: schemas.AccessoryListQuery) -> dict:
        accessory_group = ACCESSORY_GROUPS[query.group] if query.group is not None else None
        return await self._list_storefront_products(query, listing_mode="accessories", accessory_group=accessory_group)

    # UC-11 Tìm kiếm sản phẩm — Tìm theo từ khóa, lọc giá và phân trang (specs/use-cases/catalog/UC-11-search-products.md)
    async def search_products(self, query: schemas.SearchQuery) -> dict:
        return await self._list_storefront_products(query)

    # UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 3, 6 (specs/use-cases/catalog/UC-13-view-info-pages.md)
    async def get_info_page(self, slug: schemas.InfoPageSlug) -> dict[str, str]:
        titles = {"about": "Giới thiệu", "policy": "Chính sách", "faq": "Câu hỏi thường gặp"}
        return {"title": titles[slug], "template": f"catalog/info/{slug}.html"}

    async def _list_storefront_products(
        self,
        query: schemas.CollectionProductListQuery,
        *,
        listing_mode: Literal["search", "category", "collection", "accessories"] = "search",
        category_key: UUID | None = None,
        collection_key: UUID | None = None,
        accessory_group: AccessoryGroup | None = None,
    ) -> dict:
        filters = query.model_dump(exclude={"page", "min_price", "max_price", "group"}, exclude_none=True)
        exclude_accessories = filters.pop("exclude_accessories", False)
        if filters.get("q") == "":
            filters.pop("q")
        category_name = None
        group_name = None
        async with self._read_session() as db:
            taxa = await self._taxonomies(db)
            if category_key is not None:
                category_name = next(
                    (row["name"] for row in taxa["categories"] if row["key"] == category_key), None,
                )
                if category_name is None:
                    raise schemas.CatalogError("Không tìm thấy danh mục", 404)
                filters["category_key"] = category_key
                group_name = category_name
            for field, kind in _STOREFRONT_FILTERS.items():
                selected = filters.get(field)
                if selected is not None and all(row["key"] != selected for row in taxa[kind]):
                    filters.pop(field)

            product_filters = filters.copy()
            if exclude_accessories:
                filters["exclude_accessories"] = True
                accessory_category_key = next(
                    (row["key"] for row in taxa["categories"] if row["name"] == "Phụ kiện"), None,
                )
                if accessory_category_key is not None:
                    product_filters["exclude_category_key"] = accessory_category_key
            if collection_key is not None:
                group_name = next(
                    (row["name"] for row in taxa["collections"] if row["key"] == collection_key), None,
                )
                if group_name is None:
                    raise schemas.CatalogError("Không tìm thấy bộ sưu tập", 404)
                product_filters["collection_key"] = collection_key
            if listing_mode == "accessories":
                accessory_category_name = "Phụ kiện"
                accessory_category_key = next(
                    (row["key"] for row in taxa["categories"] if row["name"] == accessory_category_name), None,
                )
                if accessory_category_key is None:
                    raise schemas.CatalogError("Không tìm thấy danh mục phụ kiện", 404)
                product_filters["category_key"] = accessory_category_key
                group_name = accessory_category_name
                if accessory_group is not None:
                    product_filters["name_patterns"] = accessory_group.name_patterns
                    filters["group"] = accessory_group.slug
                    group_name = accessory_group.name
            items = await self._repository.search_products(db, product_filters)

        lower, upper = query.min_price, query.max_price
        domain = [item["min_price"] for item in items if item["min_price"] is not None]
        domain.extend(bound for bound in (lower, upper) if bound is not None)
        if lower is not None or upper is not None:
            items = [
                item for item in items
                if item["min_price"] is not None
                and (lower is None or item["min_price"] >= lower)
                and (upper is None or item["min_price"] <= upper)
            ]
        page, pages, window = _pagination(len(items), query.page, page_size=12)
        context = {
            "items": tuple(
                CatalogProductCard(item["product_id"], item["product_name"], item["image"], item["min_price"])
                for item in items[window]
            ),
            "filters": {
                **{field: str(value) if isinstance(value, UUID) else value for field, value in filters.items()},
                "q": filters.get("q", ""),
                "min_price": lower if lower is not None else "",
                "max_price": upper if upper is not None else "",
            },
            "taxa": taxa,
            "category_name": category_name,
            "listing_mode": listing_mode,
            "group_name": group_name,
            "active_collection": str(collection_key) if collection_key is not None else None,
            "total": len(items),
            "pages": pages,
            "page": page,
            "staff": False,
            "price_filter": {"min": min(domain, default=0), "max": max(domain, default=0)},
        }
        if listing_mode == "search":
            if filters.get("q"):
                page_title = "Kết quả tìm kiếm"
            elif exclude_accessories:
                gender_name = next(
                    (row["name"] for row in taxa["genders"] if row["key"] == filters.get("gender_key")), None,
                )
                page_title = f"Đồ bơi {gender_name.lower()}" if gender_name else "Đồ bơi"
            else:
                page_title = "Tất cả sản phẩm"
            context["page_title"] = page_title
        if listing_mode == "accessories":
            context["accessory_groups"] = tuple(ACCESSORY_GROUPS.values())
            context["active_group"] = accessory_group.slug if accessory_group is not None else None
        return context

    async def list_staff_products(self, query: schemas.StaffProductListQuery) -> dict:
        filters = query.model_dump(exclude={"page"}, exclude_none=True)
        async with self._read_session() as db:
            items = await self._repository.search_products(db, filters, staff=True)
        page, pages, window = _pagination(len(items), query.page, page_size=20)
        return {
            "items": items[window],
            "filters": filters,
            "total": len(items),
            "pages": pages,
            "page": page,
            "staff": True,
        }

    async def _taxonomies(self, db: AsyncSession) -> dict:
        return {kind: await self._repository.list_taxonomy(db, kind) for kind in _TAXONOMY_TABLES}

    async def get_taxonomy_page(self, kind: schemas.TaxonomyKind) -> dict:
        async with self._read_session() as db:
            return {"kind": kind, "items": await self._repository.list_taxonomy(db, kind)}

    @asynccontextmanager
    async def _read_session(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self._open_session() as db:
                yield db
        except SQLAlchemyError:
            _logger.exception("Catalog database read failed")
            raise schemas.CatalogError("Không tải được sản phẩm, vui lòng thử lại", 503) from None

    @asynccontextmanager
    async def _write_transaction(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self._open_session() as db:
                async with transaction(db):
                    yield db
        except IntegrityError:
            raise schemas.CatalogError(
                "Dữ liệu trùng hoặc đang được sử dụng; không có thay đổi nào được lưu.", 409,
            ) from None
        except SQLAlchemyError:
            _logger.exception("Catalog database write failed")
            raise schemas.CatalogError("Không thể lưu dữ liệu, vui lòng thử lại.", 503) from None

    async def _require_taxonomy_item(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, item_key: UUID,
    ) -> None:
        if await self._repository.find_taxonomy_item(db, kind, item_key, lock=True) is None:
            raise schemas.CatalogError("Không tìm thấy mục", 404)

    async def _require_unique_taxonomy_name(
        self, db: AsyncSession, kind: schemas.TaxonomyKind, name: str, *, exclude_key: UUID | None = None,
    ) -> None:
        if await self._repository.find_taxonomy_by_name(db, kind, name, exclude_key=exclude_key) is not None:
            raise schemas.CatalogError("Tên đã tồn tại", 409)

    # UC-17 Quản lý danh mục, bộ sưu tập và thuộc tính — Thêm phân loại (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def create_taxonomy(self, kind: schemas.TaxonomyKind, body: schemas.TaxonomyNameForm) -> None:
        _validate_taxonomy_name(kind, body.name)
        async with self._write_transaction() as db:
            await self._repository.lock_scope(db, f"catalog.name.{_TAXONOMY_TABLES[kind]}")
            await self._require_unique_taxonomy_name(db, kind, body.name)
            await self._repository.insert_taxonomy(db, kind, body.name)

    # UC-17 Quản lý danh mục, bộ sưu tập và thuộc tính — Sửa tên phân loại (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def rename_taxonomy(self, kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.TaxonomyNameForm) -> None:
        _validate_taxonomy_name(kind, body.name)
        async with self._write_transaction() as db:
            await self._repository.lock_scope(db, f"catalog.name.{_TAXONOMY_TABLES[kind]}")
            await self._require_taxonomy_item(db, kind, item_key)
            used = await self._repository.list_taxonomy_usage(db, kind, item_key)
            for product_key in sorted(set(used)):
                await self._require_product(db, product_key, lock=True)
                await self._require_editable(db, product_key)
            await self._require_unique_taxonomy_name(db, kind, body.name, exclude_key=item_key)
            await self._repository.update_taxonomy(db, kind, item_key, body.name)

    # UC-17 Quản lý danh mục, bộ sưu tập và thuộc tính — Xóa phân loại (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
    async def delete_taxonomy(self, kind: schemas.TaxonomyKind, item_key: UUID, body: schemas.ConfirmForm) -> None:
        async with self._write_transaction() as db:
            await self._repository.lock_scope(db, f"catalog.name.{_TAXONOMY_TABLES[kind]}")
            await self._require_taxonomy_item(db, kind, item_key)
            used = await self._repository.list_taxonomy_usage(db, kind, item_key)
            if used:
                raise schemas.CatalogError(f"Đang có {len(used)} liên kết sử dụng, không thể xóa", 409)
            await self._repository.delete_taxonomy(db, kind, item_key)

    async def _require_product(
        self, db: AsyncSession, product_key: UUID, *, lock: bool = False,
    ) -> models.Product:
        product = await self._repository.find_product_by_key(db, product_key, lock=lock)
        if product is None:
            raise schemas.CatalogError("Không tìm thấy sản phẩm", 404)
        return product

    async def _require_editable(self, db: AsyncSession, product_key: UUID) -> None:
        # Chưa có service inventory để xác nhận biến thể có phiếu nhập CONFIRMED.
        if await self._repository.list_variants_by_product_key(db, product_key):
            raise schemas.CatalogError(_UNAVAILABLE, 503)

    async def get_new_product_page(self) -> dict:
        async with self._read_session() as db:
            return {"taxa": await self._taxonomies(db), "product": None, "collection_keys": [], "locked": False}

    async def get_product_editor(self, product_key: UUID) -> dict:
        async with self._read_session() as db:
            product = await self._require_product(db, product_key)
            variants = await self._repository.list_variants_by_product_key(db, product_key)
            collection_keys = await self._repository.list_product_collection_keys(db, product_key)
            return {
                "product": product,
                "variants": variants,
                "gallery": await self._repository.list_gallery(db, product_key),
                "taxa": await self._taxonomies(db),
                "collection_keys": [str(key) for key in collection_keys],
                "locked": bool(variants),
            }

    async def _lock_product_references(self, db: AsyncSession, body: schemas.ProductBase) -> None:
        locked = await self._repository.lock_references(db, body.category_key, body.gender_key, body.collection_key)
        if not locked:
            raise schemas.CatalogError("Phân loại không còn tồn tại, vui lòng tải lại form", 409)

    async def _lock_unique_product_name(
        self, db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
    ) -> None:
        await self._repository.lock_scope(db, "catalog.name.product")
        if await self._repository.find_product_by_name(db, name, exclude_key=exclude_key) is not None:
            raise schemas.CatalogError("Tên sản phẩm đã tồn tại", 409)

    # UC-14 Quản lý sản phẩm — Tạo sản phẩm và ảnh ban đầu (specs/use-cases/catalog/UC-14-manage-products.md)
    async def create_product(self, body: schemas.ProductCreate) -> UUID:
        async with self._write_transaction() as db:
            await self._lock_product_references(db, body)
            await self._lock_unique_product_name(db, body.name)
            code = await self._repository.next_product_code(db)
            if code > 9999:
                raise schemas.CatalogError("Đã hết dải mã sản phẩm", 409)
            product_key = await self._repository.insert_product(
                db,
                models.Product(
                    product_id=f"SP-{code:04d}",
                    product_name=body.name,
                    product_description=body.description,
                    product_category_key=body.category_key,
                    product_gender_key=body.gender_key,
                ),
            )
            await self._repository.replace_collections(db, product_key, body.collection_key)
            if body.image_url:
                await self._repository.replace_gallery(
                    db, product_key, [(None, order, url) for order, url in enumerate(body.image_url, 1)],
                )
            return product_key

    # UC-14 Quản lý sản phẩm — Sửa thông tin và bộ sưu tập (specs/use-cases/catalog/UC-14-manage-products.md)
    async def update_product(self, product_key: UUID, body: schemas.ProductUpdate) -> UUID:
        async with self._write_transaction() as db:
            await self._lock_product_references(db, body)
            product = await self._require_product(db, product_key, lock=True)
            current_collections = await self._repository.list_product_collection_keys(db, product_key)
            changed = (
                body.name != product.product_name
                or body.category_key != product.product_category_key
                or body.gender_key != product.product_gender_key
                or set(body.collection_key) != set(current_collections)
            )
            changes = {"product_description": body.description}
            if changed:
                await self._require_editable(db, product_key)
                await self._lock_unique_product_name(db, body.name, exclude_key=product_key)
                changes.update(
                    product_name=body.name,
                    product_category_key=body.category_key,
                    product_gender_key=body.gender_key,
                )
            product.sqlmodel_update(changes)
            await self._repository.update_product(db, product)
            if changed:
                await self._repository.replace_collections(db, product_key, body.collection_key)
            return product_key

    # UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
    async def change_product_status(self, product_key: UUID, body: schemas.ProductStatusForm) -> None:
        async with self._write_transaction() as db:
            product = await self._require_product(db, product_key, lock=True)
            await self._require_editable(db, product_key)
            if body.status == "ACTIVE":
                raise schemas.CatalogError("Cần ít nhất một biến thể, giá theo size và ảnh trước khi mở bán", 409)
            product.sqlmodel_update({"product_status": body.status})
            await self._repository.update_product(db, product)

    # UC-14 Quản lý sản phẩm — Xóa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
    async def delete_product(self, product_key: UUID, body: schemas.ConfirmForm) -> None:
        async with self._write_transaction() as db:
            await self._require_product(db, product_key, lock=True)
            raise schemas.CatalogError(_UNAVAILABLE, 503)

    # UC-14 Quản lý sản phẩm — Cập nhật bộ ảnh (specs/use-cases/catalog/UC-14-manage-products.md)
    async def replace_gallery(self, product_key: UUID, body: schemas.GalleryForm) -> None:
        async with self._write_transaction() as db:
            product = await self._require_product(db, product_key, lock=True)
            await self._require_editable(db, product_key)
            current = {image.gallery_key: image.gallery_url for image in await self._repository.list_gallery(db, product_key)}
            images = []
            for key, order, url in zip(body.gallery_key, body.order_no, body.image_url):
                if key is not None and key not in current:
                    raise schemas.CatalogError("Ảnh không thuộc sản phẩm", 400)
                images.append((key, order, url or current[key]))
            if product.product_status == "ACTIVE" and not images:
                raise schemas.CatalogError("Không thể xóa ảnh cuối cùng khi đang bán", 409)
            await self._repository.replace_gallery(db, product_key, images)

    # UC-15 Quản lý biến thể theo size — Tạo biến thể (specs/use-cases/catalog/UC-15-manage-variants.md)
    async def create_variants(self, product_key: UUID, body: schemas.VariantBatchForm) -> None:
        async with self._write_transaction() as db:
            await self._require_product(db, product_key, lock=True)
            sizes = await self._repository.list_taxonomy(db, "sizes")
            if not set(body.size_key).issubset(size["key"] for size in sizes):
                raise schemas.CatalogError("Không tìm thấy size", 404)
            raise schemas.CatalogError(
                "Chưa hỗ trợ tạo biến thể: cần inventory tạo tồn kho trong cùng transaction.", 503,
            )

    # UC-15 Quản lý biến thể theo size — Xóa biến thể (specs/use-cases/catalog/UC-15-manage-variants.md)
    async def delete_variant(self, product_key: UUID, variant_key: UUID, body: schemas.ConfirmForm) -> None:
        async with self._write_transaction() as db:
            await self._require_product(db, product_key, lock=True)
            variants = await self._repository.list_variants_by_product_key(db, product_key)
            if all(row["variant_key"] != variant_key for row in variants):
                raise schemas.CatalogError("Không tìm thấy biến thể thuộc sản phẩm", 404)
            raise schemas.CatalogError(_UNAVAILABLE, 503)

    # UC-16 Quản lý giá bán theo size — Lưu bảng giá (specs/use-cases/catalog/UC-16-manage-size-prices.md)
    async def set_size_prices(self, product_key: UUID, body: schemas.SizePriceForm) -> None:
        async with self._write_transaction() as db:
            await self._require_product(db, product_key, lock=True)
            raise schemas.CatalogError(_UNAVAILABLE, 503)


def _validate_taxonomy_name(kind: schemas.TaxonomyKind, name: str) -> None:
    limit = 50 if kind in {"genders", "sizes"} else 255
    if len(name) > limit:
        raise schemas.CatalogError(f"Tên bắt buộc, tối đa {limit} ký tự")


def _pagination(total: int, requested_page: int, *, page_size: int) -> tuple[int, int, slice]:
    pages = (total + page_size - 1) // page_size
    page = min(requested_page, pages) if pages else 1
    return page, pages, slice((page - 1) * page_size, page * page_size)

def _accessory_size_guide(
    kind: str, label: str, name: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    if kind == "fins":
        return SizeGuide(
            title=label,
            tag="FIT-FIN · SHORT SILICONE FIN",
            intro="Bảng size dành cho chân vịt ngắn silicone. Đo chiều dài bàn chân (sai số ±3 mm). Chân vịt cần ôm vừa để hạn chế tuột khi quẫy.",
            tip="Nếu chân bạn giữa hai size, chọn cỡ nhỏ hơn để chân vịt bám chắc.",
            columns=("Size", "EU", "Chiều dài chân (mm)", "Chiều dài chân vịt (mm)"),
            rows=_FIN_ROWS,
            measure="Đặt bàn chân trên mặt phẳng rồi đo từ gót đến đầu ngón chân dài nhất.",
        )

    intro, measure = _ACCESSORY_SIZE_NOTES[kind]
    if kind == "shoes":
        sizes = {variant.size for variant in variants}
        return SizeGuide(
            title="Water Shoe",
            tag="FIT-SHOE · GIÀY & DÉP NƯỚC",
            intro=intro,
            tip="Nếu chân rộng hoặc có mu bàn chân cao, chọn lớn hơn một cỡ để thoải mái.",
            columns=("Size (EU)", "Chiều dài bàn chân", "Đối tượng tương ứng"),
            rows=tuple(row for row in _SHOE_ROWS if row[0] in sizes),
            measure=measure,
        )

    first_size = variants[0].size if variants else ""
    heading = "Cách chọn"
    note = _ACCESSORY_SELECTION_NOTES[kind]
    if kind == "dimensions":
        dimensions = re.search(r"\b(\d+)\s*[x×]\s*(\d+)\b", name, re.IGNORECASE | re.ASCII)
        dimensions = dimensions or re.fullmatch(r"(\d+)X(\d+)", first_size, re.IGNORECASE | re.ASCII)
        if dimensions:
            heading = "Kích thước"
            note = f"{dimensions[1]} × {dimensions[2]}"
    if kind == "head":
        head_range = re.fullmatch(r"(\d+)-(\d+)CM", first_size, re.IGNORECASE | re.ASCII)
        if head_range:
            heading = "Vòng đầu"
            note = f"{head_range[1]}–{head_range[2]} cm"
    return SizeGuide(
        title=label,
        intro=intro,
        columns=("Kích cỡ", heading),
        rows=tuple(("Một cỡ (OSFA)" if variant.size == "OSFA" else variant.size, note) for variant in variants),
        measure_label="Cách chọn:" if kind == "pads" else "Cách đo:",
        measure=measure,
    )


def _apparel_size_guide(
    category: str, name: str, gender: str, variants: tuple[ProductVariant, ...],
) -> SizeGuide:
    is_wetsuit = "wetsuit" in f"{category} {name}".casefold()
    title = "Wetsuit" if is_wetsuit else "Watersport"
    label = title.upper()
    if gender == "Trẻ em":
        is_baby = any(re.search(r"\(\d+Y\)", variant.size, re.IGNORECASE | re.ASCII) for variant in variants)
        is_teen = re.search(r"\bteen\b", name, re.IGNORECASE | re.ASCII) or any(
            variant.size.upper() in {"3XL", "4XL"} for variant in variants
        )
        if is_baby:
            rows, accent, fit = _BABY_WATERSPORT_ROWS, "Baby (2–5 tuổi)", "FIT-BABY"
        elif is_teen:
            rows, accent, fit = _TEEN_WATERSPORT_ROWS, "Teen (12–16 tuổi)", "FIT-TEEN"
        else:
            rows = _KIDS_WETSUIT_ROWS if is_wetsuit else _KIDS_WATERSPORT_ROWS
            accent, fit = "Trẻ em", "FIT-KIDS"
        columns = ("Size", "Chiều cao (cm)", "Cân nặng (kg)")
        intro = "Đối chiếu chiều cao và cân nặng thực tế của bé để chọn size tham khảo cho mẫu đang xem."
        tip = "Ưu tiên số đo hiện tại của bé. Độ tuổi chỉ mang tính tham khảo; kiểm tra độ vừa khi bé vận động."
        measure = "Cho bé đứng thẳng, không mang giày để đo chiều cao. Cân khi mặc đồ nhẹ; đối chiếu cả chiều cao và cân nặng trong cùng một hàng."
    elif gender == "Nam":
        rows, accent, fit = _MENS_WATERSPORT_ROWS, "Nam", "FIT-MAN"
        columns = ("Size", "Cân nặng (kg)", "Chiều cao (cm)", "Vòng ngực (cm)", "Vòng eo (cm)")
        intro = "Bảng số đo nam tham khảo cho áo và quần bơi. Với đồ bơi chuyên tập hoặc wetsuit, cần đối chiếu thêm hướng dẫn của từng mẫu."
        tip = "Ưu tiên vòng ngực khi chọn áo, vòng eo khi chọn quần. Đối chiếu thêm chiều cao và cân nặng."
        measure = "Đo vòng ngực qua phần đầy nhất, vòng eo quanh eo tự nhiên. Giữ thước ngang, sát cơ thể và không kéo căng. Đo chiều cao khi đứng thẳng, không mang giày."
    else:
        rows, accent, fit = _WOMENS_WATERSPORT_ROWS, "Nữ", "FIT-WOMAN"
        columns = ("Size", "Vòng 1 (cm)", "Vòng 2 (cm)", "Vòng 3 (cm)", "Chiều cao (cm)", "Cân nặng (kg)")
        intro = "Bảng số đo nữ tham khảo cho áo bơi, bikini, monokini, váy, quần bơi và wetsuit. Đối chiếu thêm hướng dẫn của từng mẫu khi chọn đồ chuyên tập hoặc giữ nhiệt."
        tip = "Chọn size ôm vừa khi bơi và ưu tiên số đo ba vòng."
        measure = "Dùng thước dây đo quanh ngực, eo và hông. Giữ thước ngang và tránh siết chặt."

    # XXL và 2XL cùng một nhãn quy đổi; không suy diễn số đo cho size chưa có nguồn.
    def normalize(size: str) -> str:
        name = size.upper()
        return "2XL" if name == "XXL" else name

    available = {normalize(variant.size): variant.size for variant in variants}
    covered = {normalize(row[0]) for row in rows}
    missing = tuple(
        (size, "Chưa có số đo tham khảo. Vui lòng liên hệ SOBIE để được tư vấn.")
        for key, size in available.items() if key not in covered
    )
    reference = tuple((available.get(normalize(size), size), *measurements) for size, *measurements in rows)
    return SizeGuide(
        title=title,
        accent=accent,
        tag=f"{fit} · {label}",
        intro=intro,
        tip=tip,
        columns=columns,
        rows=missing + reference,
        measure=measure,
        show_fit_note=True,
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


async def invoice_variant_details(db, variant_keys):
    """Lấy thông tin catalog cần chụp vào hóa đơn cho các dòng đơn."""
    return await repository.invoice_variant_details(db, variant_keys)


async def active_product_key(db, product_id: str):
    """Trả khóa sản phẩm đang bán cho promotion; catalog vẫn sở hữu truy vấn."""
    return await repository.active_product_key(db, product_id)


async def active_products_for_promotion(db):
    """Return only active products available for a new product promotion."""
    return await repository.active_products_for_promotion(db)


async def product_ids_by_keys(db, product_keys):
    return await repository.product_ids_by_keys(db, product_keys)


_default_catalog_service = CatalogService()


async def lock_products_and_variants(db: AsyncSession, variant_keys: set[UUID]) -> None:
    await _default_catalog_service.lock_products_and_variants(db, variant_keys)


async def bump_catalog_version(cache: CatalogVersionCache) -> None:
    await cache.incr("catalog_version")


async def get_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> dict[UUID, VariantSummary]:
    return await _default_catalog_service.get_variants(db, variant_keys)


async def get_product_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    return await _default_catalog_service.get_product_thumbnails(db, product_codes)
