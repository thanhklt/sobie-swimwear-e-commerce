"""Use case danh sách yêu thích (UC-38): thích, bỏ thích, ngăn yêu thích và trang yêu thích.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua facade của module đó.
"""

from uuid import UUID

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.catalog.facade import get_product_key, get_wishlist_products
from app.modules.promotion import facade as promotion_facade
from app.modules.shopping.errors import WishlistProductNotFound
from app.modules.shopping.repository import wishlists as wishlist_repository
from app.shared.money import discounted_price

_WISHLIST_PAGE_SIZE = 12


async def is_product_liked(session_factory, account_key: UUID, product_key: UUID) -> bool:
    async with session_factory() as db:
        wishlist_key = await wishlist_repository.read_a_wishlist_key(db, account_key)
        return wishlist_key is not None and await wishlist_repository.read_a_wishlist_item_exists(
            db, wishlist_key, product_key,
        )


# UC-38 Quản lý danh sách yêu thích — Main 1–2; E1, E2 (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def like_product(session_factory, account_key: UUID, product_id: str) -> dict:
    async with session_factory() as db, transaction(db):
        product_key = await get_product_key(db, product_id)
        if product_key is None:
            raise WishlistProductNotFound
        wishlist_key = await wishlist_repository.read_a_wishlist_key(db, account_key)
        if wishlist_key is None:
            raise RuntimeError("Chưa khởi tạo danh sách yêu thích cho tài khoản Khách hàng.")
        await wishlist_repository.create_a_wishlist_item(db, wishlist_key, product_key)
        count = await wishlist_repository.read_a_wishlist_item_count(db, account_key)
    return {"liked": True, "wishlist_count": count}


# UC-38 Quản lý danh sách yêu thích — 1a, 4b (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def unlike_product(session_factory, account_key: UUID, product_id: str) -> dict:
    async with session_factory() as db, transaction(db):
        product_key = await get_product_key(db, product_id, include_inactive=True)
        if product_key is None:
            count = await wishlist_repository.read_a_wishlist_item_count(db, account_key)
            return {"liked": False, "wishlist_count": count}
        wishlist_key = await wishlist_repository.read_a_wishlist_key(db, account_key)
        if wishlist_key is not None:
            await wishlist_repository.delete_a_wishlist_item(db, wishlist_key, product_key)
        count = await wishlist_repository.read_a_wishlist_item_count(db, account_key)
    return {"liked": False, "wishlist_count": count}


async def get_wishlist_view(session_factory, account_key: UUID) -> dict:
    async with session_factory() as db:
        product_keys = await wishlist_repository.read_wishlist_item_product_keys(db, account_key)
        items = await _wishlist_items(db, product_keys)
    return {"items": items, "wishlist_count": len(items)}


# UC-38 Quản lý danh sách yêu thích — Main 3–5; 1a, 4a, 4b, 4c (specs/use-cases/shopping/UC-38-manage-wishlist.md)
# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def get_wishlist_page(session_factory, account_key: UUID, page: int) -> dict:
    async with session_factory() as db:
        product_keys = await wishlist_repository.read_wishlist_item_product_keys(db, account_key, newest_first=True)
        total = len(product_keys)
        pages = max(1, (total + _WISHLIST_PAGE_SIZE - 1) // _WISHLIST_PAGE_SIZE)
        page = min(max(1, page), pages)
        start = (page - 1) * _WISHLIST_PAGE_SIZE
        items = await _wishlist_items(db, product_keys[start:start + _WISHLIST_PAGE_SIZE])
        options = await catalog.quick_add_options(
            (item["product_id"] for item in items if item["availability"] == "AVAILABLE"), db=db,
        )
        for item in items:
            item["quick_add"] = options.get(item["product_id"], ())
    return {"items": items, "total": total, "page": page, "pages": pages}


async def _wishlist_items(db, product_keys: list[UUID]) -> list[dict]:
    if not product_keys:
        return []
    products = await get_wishlist_products(db, product_keys)
    priced_keys = [key for key, product in products.items() if product.min_price is not None]
    promotions = await promotion_facade.product_promotions_for_products(db, priced_keys) if priced_keys else {}
    items = []
    for key in product_keys:
        row = products.get(key)
        if row is None:
            continue
        promotion = promotions.get(key)
        sale_min_price = (
            discounted_price(row.min_price, promotion["discount_percentage"])
            if row.min_price is not None and promotion else None
        )
        items.append({
            "product_key": str(key),
            "product_id": row.product_id,
            "name": row.product_name,
            "image_url": row.gallery_url,
            "detail_url": None if row.availability == "DISCONTINUED" else f"/products/{row.product_id}",
            "availability": row.availability,
            "min_price": row.min_price,
            "has_price_range": row.has_price_range,
            "sale_min_price": sale_min_price,
        })
    return items
