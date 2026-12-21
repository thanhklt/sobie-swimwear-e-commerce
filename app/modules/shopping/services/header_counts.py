"""Số trên header storefront: số lượng trong giỏ và số sản phẩm yêu thích."""

from uuid import UUID

from app.modules.shopping.repository import wishlists as wishlist_repository
from app.modules.shopping.services import carts as cart_service


async def get_header_counts(session_factory, account_key: UUID) -> dict[str, int]:
    async with session_factory() as db:
        return {
            "cart_count": await cart_service.get_cart_count(db, account_key),
            "wishlist_count": await wishlist_repository.read_a_wishlist_item_count(db, account_key),
        }
