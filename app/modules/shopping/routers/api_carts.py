"""JSON cho JS storefront: /api/v1/storefront/shopping/cart/... (UC-18 giỏ hàng)."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.identity import facade as identity_facade
from app.modules.shopping.errors import CartItemRejected, CartMergeConflict
from app.modules.shopping.routers._storefront import _NO_STORE, _Customer
from app.modules.shopping.schemas import (
    AddCartItem,
    CartItemAdded,
    CartItemRejection,
    CartItemUpdated,
    CartMergeForm,
    CartMergeResult,
    CartQtyBody,
    CartRemoveBody,
    CartView,
    GuestCartViewBody,
)
from app.modules.shopping.services import carts as cart_service
from app.shared.web.schemas import ErrorMessage

router = APIRouter(prefix="/api/v1/storefront/shopping/cart", tags=["shopping"])


def _rejection(exc: CartItemRejected) -> JSONResponse:
    body = CartItemRejection(message=str(exc), available=exc.available, in_cart=exc.in_cart)
    return JSONResponse(body.model_dump(mode="json"), 409, headers=_NO_STORE)


@router.get("")
async def cart_get(session_factory: SessionFactoryDep, request: Request, actor: _Customer) -> JSONResponse:
    view = await cart_service.get_cart_view(session_factory, actor.account_key)
    return JSONResponse(CartView.model_validate(view).model_dump(mode="json"), headers=_NO_STORE)


@router.post("/guest-view", name="cart_guest_view")
# UC-18 Quản lý giỏ hàng — Main 4; 2a, 4a; E2
async def cart_guest_view(
    session_factory: SessionFactoryDep,
    request: Request,
    body: GuestCartViewBody,
) -> JSONResponse:
    view = await cart_service.get_guest_cart_view(
        session_factory,
        ((item.variant_key, item.quantity) for item in body.items),
    )
    return JSONResponse(CartView.model_validate(view).model_dump(mode="json"), headers=_NO_STORE)


@router.post("/set-qty")
async def cart_set_qty(
    session_factory: SessionFactoryDep,
    request: Request,
    body: CartQtyBody,
    actor: _Customer,
) -> JSONResponse:
    try:
        result = await cart_service.set_cart_item_quantity(
            session_factory,
            actor.account_key,
            body.variant_key,
            body.quantity,
        )
    except CartItemRejected as exc:
        return _rejection(exc)
    return JSONResponse(CartItemUpdated.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)


@router.post("/remove")
async def cart_remove(
    session_factory: SessionFactoryDep,
    request: Request,
    body: CartRemoveBody,
    actor: _Customer,
) -> JSONResponse:
    result = await cart_service.remove_cart_item(
        session_factory,
        actor.account_key,
        body.variant_key,
    )
    return JSONResponse(CartItemUpdated.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)


@router.post("/items")
# UC-18 Quản lý giỏ hàng — Main 2; 2a; E1, E7 (specs/use-cases/shopping/UC-18-manage-cart.md)
async def cart_add(session_factory: SessionFactoryDep, request: Request, item: AddCartItem) -> JSONResponse:
    actor = request.state.auth_session
    if actor is not None and actor.role != identity_facade.Role.CUSTOMER:
        return JSONResponse(
            ErrorMessage(message="Tài khoản không thể mua hàng.").model_dump(mode="json"), 403, headers=_NO_STORE,
        )
    try:
        result = await cart_service.add_cart_item(
            session_factory,
            actor.account_key if actor else None,
            item.variant_key,
            item.quantity,
            item.guest_quantity,
        )
    except CartItemRejected as exc:
        return _rejection(exc)
    return JSONResponse(CartItemAdded.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)


@router.post("/merge")
async def cart_merge(
    session_factory: SessionFactoryDep,
    request: Request,
    actor: _Customer,
    form: Annotated[CartMergeForm, Form()],
) -> JSONResponse:
    try:
        merge_key, items = form.parsed()
    except ValueError:
        return JSONResponse(
            ErrorMessage(message="Dữ liệu giỏ hàng không hợp lệ.").model_dump(mode="json"), 400, headers=_NO_STORE,
        )
    try:
        result = await cart_service.merge_guest_cart(
            session_factory, actor.account_key, merge_key, items
        )
    except CartMergeConflict:
        return JSONResponse(
            ErrorMessage(message="Khóa gộp đã được dùng cho một giỏ khác.").model_dump(mode="json"),
            409, headers=_NO_STORE,
        )
    return JSONResponse(CartMergeResult.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)
