"""Tầng Route của module shopping: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp. Chưa triển khai.
"""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.shopping.schemas import AddCartItem
from app.modules.shopping.api_service import (
    CartItemRejected,
    CartMergeConflict,
    WishlistProductNotFound,
    add_cart_item,
    like_product,
    merge_guest_cart,
    unlike_product,
)
from app.security.session import require_roles

cart_merge_path = "/api/v1/shopping/cart/merge"
router = APIRouter()
Customer = Annotated[AuthenticatedSession, Depends(require_roles(Role.CUSTOMER))]
_NO_STORE = {"Cache-Control": "no-store"}


@router.post("/api/v1/shopping/cart/items")
# UC-18 Quản lý giỏ hàng — Main 2; 2a; E1, E7 (specs/use-cases/shopping/UC-18-manage-cart.md)
async def cart_add(request: Request, item: AddCartItem) -> JSONResponse:
    actor = request.state.auth_session
    if actor is not None and actor.role != Role.CUSTOMER:
        return JSONResponse({"message": "Tài khoản không thể mua hàng."}, 403, headers=_NO_STORE)
    try:
        result = await add_cart_item(
            request.app.state.shopping_session_factory,
            actor.account_key if actor else None,
            item.variant_key,
            item.quantity,
            item.guest_quantity,
        )
    except CartItemRejected as exc:
        return JSONResponse(
            {"message": str(exc), "available": exc.available, "in_cart": exc.in_cart},
            409, headers=_NO_STORE,
        )
    return JSONResponse(result, headers=_NO_STORE)


@router.put("/api/v1/shopping/wishlist/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — Main 1–2; E1, E2 (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_like(request: Request, product_id: str, actor: Customer) -> JSONResponse:
    try:
        await like_product(request.app.state.shopping_session_factory, actor.account_key, product_id)
    except WishlistProductNotFound:
        return JSONResponse({"message": "Không tìm thấy sản phẩm"}, 404, headers=_NO_STORE)
    return JSONResponse({"liked": True}, headers=_NO_STORE)


@router.delete("/api/v1/shopping/wishlist/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — 1a, 4b (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_unlike(request: Request, product_id: str, actor: Customer) -> JSONResponse:
    await unlike_product(request.app.state.shopping_session_factory, actor.account_key, product_id)
    return JSONResponse({"liked": False}, headers=_NO_STORE)


@router.post(cart_merge_path)
async def cart_merge(request: Request, actor: Customer) -> JSONResponse:
    async with request.form() as form:
        try:
            [merge_key] = form.getlist("merge_key")
            merge_key = UUID(str(merge_key))
            variants, quantities = form.getlist("variant_key"), form.getlist("quantity")
            if not variants or len(variants) != len(quantities):
                raise ValueError
            items: dict[UUID, int] = {}
            for variant, quantity in zip(variants, quantities):
                variant_key = UUID(str(variant))
                if not isinstance(quantity, str) or not re.fullmatch(r"[0-9]{1,10}", quantity):
                    raise ValueError
                count = int(quantity)
                if not 0 < count <= 2_147_483_647:
                    raise ValueError
                items[variant_key] = items.get(variant_key, 0) + count
        except ValueError:
            return JSONResponse({"message": "Dữ liệu giỏ hàng không hợp lệ."}, 400, headers=_NO_STORE)
    try:
        result = await merge_guest_cart(
            request.app.state.shopping_session_factory, actor.account_key, merge_key, items
        )
    except CartMergeConflict:
        return JSONResponse({"message": "Khóa gộp đã được dùng cho một giỏ khác."}, 409, headers=_NO_STORE)
    return JSONResponse(result, headers=_NO_STORE)
