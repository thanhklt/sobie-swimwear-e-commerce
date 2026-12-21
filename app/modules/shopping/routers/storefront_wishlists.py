"""Trang storefront: /account/wishlist (UC-38 trang yêu thích của Khách hàng)."""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.error.exceptions import SessionAccessError
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.modules.shopping.routers._storefront import _NO_STORE
from app.modules.shopping.schemas import WishlistPageQuery
from app.modules.shopping.services import wishlists as wishlist_service
from app.shared.web.rendering import templates

router = APIRouter(prefix="/account/wishlist", tags=["shopping"])


@router.get(
    "", response_class=HTMLResponse, name="customer_wishlist",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-38 Quản lý danh sách yêu thích — Main 3–5; 1a, 4a, 4b, 4c (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def customer_wishlist(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[WishlistPageQuery, Query()],
) -> Response:
    actor = request.state.auth_session
    if actor is None:
        login = request.url_for("storefront_login").path
        return_query = urlencode({"return_url": request.url_for("customer_wishlist").path})
        return RedirectResponse(f"{login}?{return_query}", status_code=303, headers=_NO_STORE)
    if actor.role != identity_facade.Role.CUSTOMER:
        raise SessionAccessError(status_code=403)

    view = await wishlist_service.get_wishlist_page(
        session_factory, actor.account_key, query.page,
    )
    return templates.TemplateResponse(
        request, "shopping/storefront/wishlists/list.html",
        {"active_nav": "account", **view}, headers=_NO_STORE,
    )
