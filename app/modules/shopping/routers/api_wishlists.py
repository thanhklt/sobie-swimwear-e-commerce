"""JSON cho JS storefront: /api/v1/storefront/shopping/wishlist/... (UC-38 yêu thích)."""

from typing import Annotated

from fastapi import APIRouter, Path, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.shopping.errors import WishlistProductNotFound
from app.modules.shopping.routers._storefront import _NO_STORE, _Customer
from app.modules.shopping.schemas import WishlistItemParams, WishlistToggle, WishlistView
from app.modules.shopping.services import wishlists as wishlist_service
from app.shared.web.schemas import ErrorMessage

router = APIRouter(prefix="/api/v1/storefront/shopping/wishlist", tags=["shopping"])


@router.get("", name="wishlist_get")
async def wishlist_get(session_factory: SessionFactoryDep, request: Request, actor: _Customer) -> JSONResponse:
    view = await wishlist_service.get_wishlist_view(session_factory, actor.account_key)
    return JSONResponse(WishlistView.model_validate(view).model_dump(mode="json"), headers=_NO_STORE)


@router.put("/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — Main 1–2; E1, E2 (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_like(
    session_factory: SessionFactoryDep,
    request: Request, params: Annotated[WishlistItemParams, Path()], actor: _Customer,
) -> JSONResponse:
    try:
        result = await wishlist_service.like_product(
            session_factory, actor.account_key, params.product_id
        )
    except WishlistProductNotFound:
        return JSONResponse(
            ErrorMessage(message="Không tìm thấy sản phẩm").model_dump(mode="json"), 404, headers=_NO_STORE,
        )
    return JSONResponse(WishlistToggle.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)


@router.delete("/items/{product_id}")
# UC-38 Quản lý danh sách yêu thích — 1a, 4b (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def wishlist_unlike(
    session_factory: SessionFactoryDep,
    request: Request, params: Annotated[WishlistItemParams, Path()], actor: _Customer,
) -> JSONResponse:
    result = await wishlist_service.unlike_product(
        session_factory, actor.account_key, params.product_id
    )
    return JSONResponse(WishlistToggle.model_validate(result).model_dump(mode="json"), headers=_NO_STORE)
