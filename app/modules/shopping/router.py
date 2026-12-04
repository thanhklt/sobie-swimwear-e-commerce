"""Tầng Route của module shopping: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp. Chưa triển khai.
"""

import re
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from pydantic import BaseModel, Field

from app.error.exceptions import SessionAccessError
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.modules.shopping.schemas import AddCartItem, GuestCartViewBody, WishlistPageQuery
from app.modules.shopping.service import (
    CartItemRejected,
    CartMergeConflict,
    WishlistProductNotFound,
    add_cart_item,
    get_cart_view,
    get_guest_cart_view,
    get_wishlist_page,
    get_wishlist_view,
    like_product,
    merge_guest_cart,
    remove_cart_item,
    set_cart_item_quantity,
    unlike_product,
)
from app.security.session import require_roles
from app.shared.web.rendering import templates

cart_merge_path = "/api/v1/shopping/cart/merge"
router = APIRouter(tags=["shopping"])
Customer = Annotated[identity_facade.AuthenticatedSession, Depends(require_roles(identity_facade.Role.CUSTOMER))]
_NO_STORE = {"Cache-Control": "no-store"}


class CartQtyBody(BaseModel):
    variant_key: UUID
    quantity: int = Field(ge=0, le=2_147_483_647)


class CartRemoveBody(BaseModel):
    variant_key: UUID


@router.get("/api/v1/shopping/cart")
async def cart_get(request: Request, actor: Customer) -> JSONResponse:
    view = await get_cart_view(request.app.state.shopping_session_factory, actor.account_key)
    return JSONResponse(view, headers=_NO_STORE)


@router.post("/api/v1/shopping/cart/guest-view", name="cart_guest_view")
# UC-18 Quản lý giỏ hàng — Main 4; 2a, 4a; E2
async def cart_guest_view(request: Request, body: GuestCartViewBody) -> JSONResponse:
    view = await get_guest_cart_view(
        request.app.state.shopping_session_factory,
        ((item.variant_key, item.quantity) for item in body.items),
    )
    return JSONResponse(view, headers=_NO_STORE)


@router.post("/api/v1/shopping/cart/set-qty")
async def cart_set_qty(request: Request, body: CartQtyBody, actor: Customer) -> JSONResponse:
    try:
        result = await set_cart_item_quantity(
            request.app.state.shopping_session_factory,
            actor.account_key,
            body.variant_key,
            body.quantity,
        )
    except CartItemRejected as exc:
        return JSONResponse(
            {"message": str(exc), "available": exc.available, "in_cart": exc.in_cart},
            409,
            headers=_NO_STORE,
        )
    return JSONResponse(result, headers=_NO_STORE)


@router.post("/api/v1/shopping/cart/remove")
async def cart_remove(request: Request, body: CartRemoveBody, actor: Customer) -> JSONResponse:
    result = await remove_cart_item(
        request.app.state.shopping_session_factory,
        actor.account_key,
        body.variant_key,
    )
    return JSONResponse(result, headers=_NO_STORE)


@router.post("/api/v1/shopping/cart/items")
# UC-18 Quản lý giỏ hàng — Main 2; 2a; E1, E7 (specs/use-cases/shopping/UC-18-manage-cart.md)
async def cart_add(request: Request, item: AddCartItem) -> JSONResponse:
    actor = request.state.auth_session
    if actor is not None and actor.role != identity_facade.Role.CUSTOMER:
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


@router.get(
    "/account/wishlist", response_class=HTMLResponse, name="customer_wishlist",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-38 Quản lý danh sách yêu thích — Main 3–5; 1a, 4a, 4b, 4c (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def customer_wishlist(request: Request, query: Annotated[WishlistPageQuery, Query()]) -> Response:
    actor = request.state.auth_session
    if actor is None:
        login = request.url_for("storefront_login").path
        return_query = urlencode({"return_url": request.url_for("customer_wishlist").path})
        return RedirectResponse(f"{login}?{return_query}", status_code=303, headers=_NO_STORE)
    if actor.role != identity_facade.Role.CUSTOMER:
        raise SessionAccessError(status_code=403)

    try:
        page = int(query.page) if re.fullmatch(r"[0-9]+", query.page) else 1
    except ValueError:
        page = 1
    view = await get_wishlist_page(request.app.state.shopping_session_factory, actor.account_key, page)
    return templates.TemplateResponse(
        request, "shopping/wishlist.html",
        {"active_nav": "account", **view}, headers=_NO_STORE,
    )


@router.get("/api/v1/shopping/wishlist", name="wishlist_get")
async def wishlist_get(request: Request, actor: Customer) -> JSONResponse:
    view = await get_wishlist_view(request.app.state.shopping_session_factory, actor.account_key)
    return JSONResponse(view, headers=_NO_STORE)


@router.put("/api/v1/shopping/wishlist/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — Main 1–2; E1, E2 (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_like(request: Request, product_id: str, actor: Customer) -> JSONResponse:
    try:
        result = await like_product(
            request.app.state.shopping_session_factory, actor.account_key, product_id
        )
    except WishlistProductNotFound:
        return JSONResponse({"message": "Không tìm thấy sản phẩm"}, 404, headers=_NO_STORE)
    return JSONResponse(result, headers=_NO_STORE)


@router.delete("/api/v1/shopping/wishlist/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — 1a, 4b (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_unlike(request: Request, product_id: str, actor: Customer) -> JSONResponse:
    result = await unlike_product(
        request.app.state.shopping_session_factory, actor.account_key, product_id
    )
    return JSONResponse(result, headers=_NO_STORE)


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
