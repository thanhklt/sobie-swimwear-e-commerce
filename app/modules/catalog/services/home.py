from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import urlencode
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import cache, schemas
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.repository import storefront as storefront_repository
from app.modules.catalog.schemas import HomePage
from app.modules.catalog.services import _common
from app.modules.catalog.services import lookups as lookups_service


# UC-09 Xem trang chủ — Bước 3, ưu tiên sản phẩm còn hàng và hiển thị banner theo vị trí (specs/use-cases/catalog/UC-09-view-home-page.md)
# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def get_home_page(session_factory: Callable[[], AsyncSession]) -> HomePage:
    from app.modules.promotion import facade as promotion
    from app.modules.reporting import facade as reporting

    async with _common._read_session(session_factory) as db:
        ranked = await reporting.get_top_sellers(db)
        best_rows = await storefront_repository.read_products_for_home(
            db, 15, product_ids=[seller.product_id for seller in ranked[:15]],
        )
        products = await _common._storefront_products(db)
        cards = await _home_cards(session_factory, db, best_rows, products)
        best_cards = [cards[row.product_key] for row in best_rows]
        best_cards.sort(key=lambda card: card.out_of_stock)
        new_rows = _common._sort_products(products, "newest")[:8]
        taxa = await _common._storefront_taxa(db)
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
                _common._listing_card(row)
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


# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def _home_cards(
    session_factory: Callable[[], AsyncSession],
    db: AsyncSession, rows, products: list[cache.Product] | None = None,
) -> dict[UUID, schemas.HomeProductCard]:
    availability = await _common._product_availability(db, rows)
    product_ids = {row.product_id for row in rows}
    options = (
        await lookups_service.quick_add_options(session_factory, product_ids, db=db)
        if products is None else _common._quick_add_by_id(products, product_ids)
    )
    cards = {}
    for row in rows:
        percent, in_stock, sale_by_size = availability[row.product_key]
        cards[row.product_key] = _common._home_card(
            row.product_id, row.product_name, row.image_url, int(row.min_price), int(row.max_price),
            percent, not in_stock, options.get(row.product_id, ()), sale_by_size,
        )
    return cards
