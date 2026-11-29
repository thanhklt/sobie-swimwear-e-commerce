"""Tầng Route của module catalog: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp.
"""

from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from app.modules.catalog import service
from app.modules.catalog.accessory_groups import ACCESSORY_GROUPS
from app.modules.catalog.schemas import CatalogGroupKind
from app.modules.identity.facade import Role
from app.modules.shopping.service import get_cart_count
from app.shared.web.rendering import templates

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}


def storefront_home(request: Request) -> Response:
    return templates.TemplateResponse(
        request,
        "catalog/home.html",
        {"home": service.get_home_page()},
        headers={
            "Cache-Control": "private, no-cache",
            "Referrer-Policy": "strict-origin",
            "Vary": "Accept",
        },
    )


def _product_not_found(request: Request) -> Response:
    return templates.TemplateResponse(
        request, "error.html", {
            "title": "Không tìm thấy sản phẩm",
            "message": "Sản phẩm đã ngừng bán hoặc không tồn tại.",
            "link_path": request.url_for("root").path,
            "link_label": "Về trang chủ",
        }, status_code=404, headers=_NO_STORE,
    )


@router.get("/phu-kien", response_class=HTMLResponse)
async def storefront_accessories(request: Request, nhom: str | None = None) -> Response:
    session_factory = request.app.state.catalog_session_factory
    if nhom is not None:
        group = ACCESSORY_GROUPS.get(nhom)
        if group is None:
            return _product_not_found(request)
        products = await service.get_accessories_by_group(session_factory, group)
        return templates.TemplateResponse(
            request, "catalog/product_group.html",
            {"group_name": group.name, "products": products, "active_nav": "accessories"},
            headers=_NO_STORE,
        )

    products = await service.get_accessory_index(session_factory)
    if not products:
        return _product_not_found(request)
    return RedirectResponse(
        request.url_for("storefront_product_detail", product_id=products[0].product_id).path,
        status_code=307, headers=_NO_STORE,
    )


@router.get("/api/v1/catalog/navigation")
async def storefront_navigation(request: Request) -> JSONResponse:
    groups = await service.get_navigation_groups(request.app.state.catalog_session_factory)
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
    request: Request, kind: CatalogGroupKind, group_key: UUID,
) -> Response:
    result = await service.get_catalog_group(request.app.state.catalog_session_factory, kind, group_key)
    if result is None:
        return templates.TemplateResponse(
            request, "error.html", {
                "title": "Không tìm thấy nhóm sản phẩm",
                "message": "Danh mục hoặc bộ sưu tập này không tồn tại.",
                "link_path": request.url_for("root").path,
                "link_label": "Về trang chủ",
            }, status_code=404, headers=_NO_STORE,
        )
    group_name, products = result
    active_nav = "products" if kind == "danh-muc" else "collections"
    return templates.TemplateResponse(
        request, "catalog/product_group.html",
        {"group_name": group_name, "products": products, "active_nav": active_nav},
        headers=_NO_STORE,
    )


@router.get("/products/{product_id}", response_class=HTMLResponse)
async def storefront_product_detail(request: Request, product_id: str) -> Response:
    session_factory = request.app.state.catalog_session_factory
    product = await service.get_product_detail(session_factory, product_id)
    if product is None:
        return _product_not_found(request)

    actor = request.state.auth_session
    is_customer = actor is not None and actor.role == Role.CUSTOMER
    cart_count = await get_cart_count(session_factory, actor.account_key) if is_customer else 0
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
    }
    return templates.TemplateResponse(
        request, "catalog/product_detail.html",
        {"product": product, "page_data": page_data, "cart_count": cart_count},
        headers=_NO_STORE,
    )
