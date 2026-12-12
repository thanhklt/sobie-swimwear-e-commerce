"""Khởi tạo giỏ hàng và danh sách yêu thích cho tài khoản Khách hàng mới (gọi từ identity)."""

from typing import TYPE_CHECKING
from uuid import UUID

from app.modules.shopping.repository import carts as cart_repository
from app.modules.shopping.repository import wishlists as wishlist_repository

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


# UC-01 Đăng ký tài khoản — Main 7; 1b.4; E6 (specs/use-cases/identity/UC-01-register-account.md)
async def initialize_customer_shopping(db: "AsyncSession", *, account_key: UUID) -> None:
    await cart_repository.create_a_cart(db, account_key=account_key)
    await wishlist_repository.create_a_wishlist(db, account_key=account_key)
