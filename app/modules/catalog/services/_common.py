import logging
import unicodedata
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.transaction import transaction
from app.modules.catalog import cache, schemas
from app.modules.catalog._hard_code_value import SIZES_BY_TYPE
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.repository import storefront as storefront_repository
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.schemas import CatalogGroup
from app.modules.catalog.services import stock as stock_service
from app.shared.money import discounted_price


NOTICE = "Demo catalog: chưa tích hợp tồn kho, khuyến mãi, bán chạy, giỏ hàng và yêu thích."
_logger = logging.getLogger(__name__)


_TAXONOMY_TABLES = {
    "categories": "category",
    "collections": "collection",
    "genders": "gender",
    "sizes": "size",
}


async def _product_availability(db: AsyncSession, rows):
    from app.modules.promotion import facade as promotion

    rows_by_key = {row.product_key: row for row in rows}
    if not rows_by_key:
        return {}
    discounts = await promotion.product_promotions_for_products(db, rows_by_key)
    stock = await stock_service.get_stock(db, {key for row in rows_by_key.values() for key in row.variant_keys})
    availability = {}
    for key, row in rows_by_key.items():
        in_stock = {vk for vk in row.variant_keys if stock.get(vk, 0) > 0}
        discount = discounts.get(key)
        eligible_prices = set()
        if discount and in_stock:
            eligible_prices = {
                int(price) for vk, price in zip(row.variant_keys, row.variant_prices, strict=True)
                if vk in in_stock and promotion.affordable_sale_price(int(price), discount) is not None
            }
        percent = Decimal(discount["discount_percentage"]) if row.min_price in eligible_prices else None
        availability[key] = percent, in_stock, bool(eligible_prices) and percent is None
    return availability


# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def _storefront_products(db: AsyncSession) -> list[cache.Product]:
    products = await cache.read(cache.PRODUCTS, cache.PRODUCT_LIST)
    # Bỏ qua bản cache cũ chưa phân biệt ưu đãi theo size.
    if products is not None and all("sale_by_size" in item.model_fields_set for item in products):
        return products

    rows = await storefront_repository.read_products_for_storefront(db)
    keys = [row.product_key for row in rows]
    categories = await taxonomy_repository.read_products_taxonomies(db, "categories", keys) if keys else {}
    collections = await taxonomy_repository.read_products_taxonomies(db, "collections", keys) if keys else {}
    availability = await _product_availability(db, rows)
    products = []
    for row in rows:
        percent, in_stock, sale_by_size = availability[row.product_key]
        products.append(cache.Product(
            product_key=row.product_key, product_id=row.product_id, product_name=row.product_name,
            product_description=row.product_description, product_created_at=row.product_created_at,
            image=row.image, min_price=int(row.min_price), max_price=int(row.max_price),
            categories=categories.get(row.product_key, []),
            gender=cache.Taxon(key=row.product_gender_key, name=row.gender_name),
            collections=collections.get(row.product_key, []),
            size_keys=row.size_keys, sellable_size_keys=row.sellable_size_keys,
            discount_percent=percent, sale_by_size=sale_by_size, out_of_stock=not in_stock,
            variants=[
                cache.CardVariant(variant_key=key, size_name=name, in_stock=key in in_stock)
                for key, name in zip(row.variant_keys, row.variant_size_names, strict=True)
            ],
        ))
    await cache.write(cache.PRODUCTS, cache.PRODUCT_LIST, products)
    return products


async def _storefront_taxa(db: AsyncSession) -> cache.Taxa:
    taxa = await cache.read(cache.TAXA, cache.TAXONOMIES)
    if taxa is None:
        taxa = cache.Taxa(
            categories=await taxonomy_repository.read_taxonomies(db, "categories"),
            collections=await taxonomy_repository.read_collections_for_staff(db),
            genders=await taxonomy_repository.read_taxonomies(db, "genders"),
            sizes=await taxonomy_repository.read_taxonomies(db, "sizes"),
            navigation=tuple(
                CatalogGroup(row.group_key, row.name, row.kind)
                for row in await storefront_repository.read_taxonomies_for_navigation(db)
            ),
        )
        await cache.write(cache.TAXA, cache.TAXONOMIES, taxa)
    return taxa


async def _taxonomies(db: AsyncSession) -> dict:
    return {kind: await taxonomy_repository.read_taxonomies(db, kind) for kind in _TAXONOMY_TABLES}


@asynccontextmanager
async def _read_session(session_factory: Callable[[], AsyncSession]) -> AsyncIterator[AsyncSession]:
    try:
        async with session_factory() as db:
            yield db
    except (SQLAlchemyError, OSError):
        _logger.exception("Catalog database read failed")
        raise CatalogError("Không tải được sản phẩm, vui lòng thử lại", 503) from None


@asynccontextmanager
async def _write_transaction(session_factory: Callable[[], AsyncSession]) -> AsyncIterator[AsyncSession]:
    try:
        async with session_factory() as db:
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
    db: AsyncSession, kind: schemas.TaxonomyKind, item_key: UUID,
    *, lock: bool = False, key_share: bool = False,
):
    item = await taxonomy_repository.read_a_taxonomy(db, kind, item_key, lock=lock, key_share=key_share)
    if item is None:
        label = "danh mục" if kind == "categories" else "bộ sưu tập"
        raise CatalogError(f"Không tìm thấy {label}", 404)
    return item


async def _lock_category_sizes(db: AsyncSession) -> None:
    # Dùng cùng khóa với tạo/sửa/xóa danh mục để kiểm tra C4 và ghi trong một giao dịch.
    await taxonomy_repository.create_a_catalog_lock(db, f"catalog.name.{_TAXONOMY_TABLES['categories']}")


def _check_size_type(size_type: schemas.SizeType, names: set[str], *, field: str) -> None:
    if not names.issubset(SIZES_BY_TYPE[size_type]):
        message = "Size của biến thể không thuộc loại size của danh mục"
        raise CatalogError(message, 409, errors={field: message})


def _home_card(product_id, name, image, price, max_price, percent, out_of_stock, quick_add, sale_by_size) -> schemas.HomeProductCard:
    return schemas.HomeProductCard(
        product_id=product_id,
        name=name,
        image_url=image or "/static/images/products/placeholder.svg",
        price=price,
        max_price=max_price,
        max_sale_price=discounted_price(max_price, percent) if percent is not None else None,
        sale_price=discounted_price(price, percent) if percent is not None else None,
        discount_percent=percent,
        sale_by_size=sale_by_size,
        colors=(),
        out_of_stock=out_of_stock,
        detail_url=f"/products/{product_id}",
        quick_add=() if out_of_stock else quick_add,
    )


def _listing_card(row: cache.Product) -> schemas.HomeProductCard:
    return _home_card(
        row.product_id, row.product_name, row.image, row.min_price, row.max_price,
        row.discount_percent, row.out_of_stock, _card_quick_add(row), row.sale_by_size,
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


def _pagination(total: int, requested_page: int, *, page_size: int) -> tuple[int, int, slice]:
    pages = (total + page_size - 1) // page_size
    page = min(requested_page, pages) if pages else 1
    return page, pages, slice((page - 1) * page_size, page * page_size)
