"""Tầng Route của module catalog: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp.
"""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.catalog.accessory_groups import ACCESSORY_GROUPS
from app.modules.catalog.schemas import AccessoryQuery, CatalogGroupParams, ProductDetailParams
from app.modules.catalog.service import CatalogService
from app.modules.identity.facade import Role
from app.modules.shopping.service import get_cart_count, is_product_liked
from app.shared.web.rendering import templates

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}
_PRODUCT_NOT_FOUND = ("Không tìm thấy sản phẩm", "Sản phẩm đã ngừng bán hoặc không tồn tại.")
_GROUP_NOT_FOUND = ("Không tìm thấy nhóm sản phẩm", "Danh mục hoặc bộ sưu tập này không tồn tại.")

register_validation_page("storefront_product_detail", *_PRODUCT_NOT_FOUND)
register_validation_page("storefront_catalog_group", *_GROUP_NOT_FOUND)
register_validation_page("storefront_accessories", *_PRODUCT_NOT_FOUND)


async def get_catalog_service(request: Request) -> CatalogService:
    return request.app.state.catalog


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


def storefront_home(request: Request, catalog: CatalogService) -> Response:
    return templates.TemplateResponse(
        request,
        "catalog/home.html",
        {"home": catalog.get_home_page()},
        headers={
            "Cache-Control": "private, no-cache",
            "Referrer-Policy": "strict-origin",
            "Vary": "Accept",
        },
    )


@router.get("/phu-kien", response_class=HTMLResponse)
async def storefront_accessories(
    request: Request, query: Annotated[AccessoryQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if query.nhom is None:
        group_name = "Phụ kiện"
        products = await catalog.get_accessory_index()
    else:
        group = ACCESSORY_GROUPS[query.nhom]
        group_name = group.name
        products = await catalog.get_accessories_by_group(group)
    return templates.TemplateResponse(
        request, "catalog/product_group.html",
        {"group_name": group_name, "products": products, "active_nav": "accessories"},
        headers=_NO_STORE,
    )


@router.get("/api/v1/catalog/navigation")
async def storefront_navigation(request: Request, catalog: CatalogServiceDep) -> JSONResponse:
    groups = await catalog.get_navigation_groups()
    menus: dict[str, list[dict[str, str]]] = {"danh-muc": [], "bo-suu-tap": []}
    for group in groups:
        menus[group.kind].append({
            "name": group.name,
            "url": request.url_for(
                "storefront_catalog_group", kind=group.kind, group_key=str(group.key),
            ).path,
        })
    return JSONResponse(menus, headers=_NO_STORE)


@router.get("/san-pham/{kind}/{group_key}", response_class=HTMLResponse)
async def storefront_catalog_group(
    request: Request, params: Annotated[CatalogGroupParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    result = await catalog.get_catalog_group(params.kind, params.group_key)
    if result is None:
        return render_not_found_page(request, *_GROUP_NOT_FOUND)
    group_name, products = result
    active_nav = "products" if params.kind == "danh-muc" else "collections"
    return templates.TemplateResponse(
        request, "catalog/product_group.html",
        {"group_name": group_name, "products": products, "active_nav": active_nav},
        headers=_NO_STORE,
    )


@router.get("/products/{product_id}", response_class=HTMLResponse)
# UC-12 Xem chi tiết sản phẩm — Main 1–2; 2a, 2b, 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
async def storefront_product_detail(
    request: Request, params: Annotated[ProductDetailParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    product_id = params.product_id
    product = await catalog.get_product_detail(product_id)
    if product is None:
        return render_not_found_page(request, *_PRODUCT_NOT_FOUND)

    actor = request.state.auth_session
    is_customer = actor is not None and actor.role == Role.CUSTOMER
    cart_count = 0
    liked = False
    if is_customer:
        shopping_sessions = request.app.state.shopping_session_factory
        cart_count = await get_cart_count(shopping_sessions, actor.account_key)
        liked = await is_product_liked(shopping_sessions, actor.account_key, product.key)
    return_url = request.url_for("storefront_product_detail", product_id=product_id).path
    login_url = request.url_for("storefront_login").path + "?" + urlencode({"return_url": return_url})
    page_data = {
        "name": product.name,
        "category": product.category,
        "gender": product.gender,
        "isAccessory": product.category == "Phụ kiện",
        "images": product.images,
        "variants": [
            {"key": str(variant.key), "label": variant.size,
             "price": variant.price, "stockQuantity": variant.stock}
            for variant in product.variants
        ],
        "minimumPrice": product.minimum_price,
        "maximumPrice": product.maximum_price,
        "isCustomer": is_customer,
        "cartUrl": request.url_for("cart_add").path,
        "liked": liked,
        "wishlistUrl": request.url_for("wishlist_like", product_id=product_id).path,
        "loginUrl": login_url,
    }
    return templates.TemplateResponse(
        request, "catalog/product_detail.html",
        {"product": product, "page_data": page_data, "cart_count": cart_count},
        headers=_NO_STORE,
    )
