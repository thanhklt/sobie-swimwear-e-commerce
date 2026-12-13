from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import schemas
from app.modules.catalog.repository import products as product_repository
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.repository import variants as variant_repository
from app.modules.catalog.schemas import VariantSummary
from app.modules.catalog.services import _common
from app.modules.catalog.services import stock as stock_service


@dataclass(frozen=True)
class WishlistProduct:
    product_id: str
    product_name: str
    gallery_url: str | None
    availability: Literal["AVAILABLE", "OUT_OF_STOCK", "DISCONTINUED"]
    min_price: int | None = None
    has_price_range: bool = False


async def get_cart_variants(db: AsyncSession, variant_keys: Iterable[UUID]):
    return await variant_repository.read_variants_for_cart(db, variant_keys)


async def find_variant_keys_by_product_name(db: AsyncSession, q: str) -> list[UUID]:
    return await variant_repository.read_variants_keys_by_product_name(db, q)


async def get_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
    return await product_repository.read_products_by_keys(db, product_keys)


async def get_product_variant_prices(
    db: AsyncSession, product_keys: Iterable[UUID],
) -> dict[UUID, list[dict[str, object]]]:
    return await variant_repository.read_variants_prices_for_products(db, product_keys)


async def get_wishlist_products(
    db: AsyncSession, product_keys: Iterable[UUID],
) -> dict[UUID, WishlistProduct]:
    products = await product_repository.read_products_by_keys(db, product_keys)
    variants = await variant_repository.read_variants_for_wishlist(db, products) if products else []
    sellable_variants = [
        (product_key, variant_key)
        for product_key, variant_key, price in variants
        if products[product_key].product_status == "ACTIVE" and price is not None and price > 0
    ]
    stock = await stock_service.get_stock(db, [key for _, key in sellable_variants]) if sellable_variants else {}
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


async def get_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool = False) -> UUID | None:
    return await product_repository.read_a_product_key(db, product_id, include_inactive=include_inactive)


async def product_ids_for_variants(
    db: AsyncSession, variant_keys: Iterable[UUID],
) -> dict[UUID, str]:
    return await variant_repository.read_variants_product_ids(db, variant_keys)


# UC-18–UC-20 — Tra thông tin biến thể và giá bán hiện tại cho giỏ hàng và đặt hàng.
# UC-37 Xem dashboard — AC-3 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> dict[UUID, VariantSummary]:
    """Tra cứu theo ID, bao gồm biến thể thuộc sản phẩm đã ngừng bán."""
    if not variant_keys:
        return {}
    return await variant_repository.read_variants(db, variant_keys)


# UC-37 AC-3 và AC-4 — Tra ảnh đại diện cho sản phẩm bán chạy và các SKU tồn thấp.
async def get_product_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    if not product_codes:
        return {}
    return await product_repository.read_products_thumbnails(db, product_codes)


# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def quick_add_options(
    session_factory: Callable[[], AsyncSession], product_ids: Iterable[str], *, db: AsyncSession | None = None,
) -> dict[str, tuple[schemas.QuickAddOption, ...]]:
    ids = set(product_ids)
    if not ids:
        return {}
    if db is None:
        async with _common._read_session(session_factory) as session:
            products = await _common._storefront_products(session)
    else:
        products = await _common._storefront_products(db)
    return _common._quick_add_by_id(products, ids)


async def get_inventory_variants(
    db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False,
) -> list[dict]:
    return await variant_repository.read_variants_for_inventory(db, variant_keys, lock=lock)


async def list_inventory_variants(
    db: AsyncSession, *, q: str = "", category_key: UUID | None = None,
    offset: int = 0, limit: int | None = 20, sort: str = "name_asc", max_quantity: int | None = None,
) -> tuple[list[dict], int]:
    return await variant_repository.read_variants_for_inventory_page(
        db, q=q, category_key=category_key, offset=offset, limit=limit, sort=sort, max_quantity=max_quantity,
    )


async def inventory_products(db: AsyncSession, **filters):
    products, variants, count = await variant_repository.read_products_for_inventory(db, **filters)
    images = await product_repository.read_products_by_keys(db, [p.product_key for p in products])
    sizes = defaultdict(list)
    for variant in variants:
        sizes[variant.variant_product_key].append(variant)
    return [
        dict(product_id=p.product_id, product_name=p.product_name, total=p.total,
             category_key=p.product_category_key, image=images[p.product_key].gallery_url,
             sizes=sizes[p.product_key])
        for p in products
    ], count


async def inventory_categories(db: AsyncSession) -> list[dict]:
    return await taxonomy_repository.read_categories_for_inventory(db)


async def invoice_variant_details(db, variant_keys):
    """Lấy thông tin catalog cần chụp vào hóa đơn cho các dòng đơn."""
    return await variant_repository.read_variants_for_invoice(db, variant_keys)


async def active_product_key(db, product_id: str):
    """Trả khóa sản phẩm đang bán cho promotion; catalog vẫn sở hữu truy vấn."""
    return await product_repository.read_a_product_active_key(db, product_id)


async def active_products_for_promotion(db):
    """Return only active products available for a new product promotion."""
    return await product_repository.read_products_for_promotion(db)


async def product_ids_by_keys(db, product_keys):
    return await product_repository.read_products_ids_by_keys(db, product_keys)


async def search_staff_products(db: AsyncSession, q: str, limit: int) -> tuple[list[dict], int]:
    return await product_repository.read_products_for_staff(db, q, limit)
