"""Tầng Route của module catalog: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp.
"""

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.routing import APIRoute

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.catalog import schemas
from app.modules.catalog.schemas import ProductDetailParams
from app.modules.catalog.service import CatalogService
from app.modules.identity.facade import Role
from app.modules.shopping.service import get_cart_count, is_product_liked
from app.shared.web.rendering import templates

router = APIRouter()
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}
_PRODUCT_NOT_FOUND = ("Không tìm thấy sản phẩm", "Sản phẩm đã ngừng bán hoặc không tồn tại.")

register_validation_page("storefront_product_detail", *_PRODUCT_NOT_FOUND)


async def get_catalog_service(request: Request) -> CatalogService:
    return request.app.state.catalog


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


# UC-09 Xem trang chủ — Hiển thị trang chủ và liên kết danh mục (specs/use-cases/catalog/UC-09-view-home-page.md)
async def storefront_home(request: Request, catalog: CatalogService) -> Response:
    return templates.TemplateResponse(
        request,
        "catalog/home.html",
        {"home": await catalog.get_home_page()},
        headers={
            "Cache-Control": "private, no-cache",
            "Referrer-Policy": "strict-origin",
            "Vary": "Accept",
        },
    )


@router.get("/api/v1/catalog/navigation")
async def storefront_navigation(request: Request, catalog: CatalogServiceDep) -> JSONResponse:
    groups = await catalog.get_navigation_groups()
    menus: dict[str, list[dict[str, str]]] = {"danh-muc": [], "bo-suu-tap": []}
    for group in groups:
        if group.kind == "danh-muc":
            url = request.url_for("storefront_category_products", category_key=group.key)
        else:
            url = request.url_for("storefront_collection_products", collection_key=group.key)
        menus[group.kind].append({"name": group.name, "url": url.path})
    return JSONResponse(menus, headers=_NO_STORE)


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


_CATALOG_CACHE = {"Cache-Control": "private, no-cache"}


def _storefront_error(
    request: Request, message: str, status: int, *, errors: dict[str, str] | None = None,
) -> Response:
    return templates.TemplateResponse(
        request,
        "catalog/info_page.html",
        {"title": message, "errors": errors or {}},
        status_code=status,
        headers=_CATALOG_CACHE,
    )


class CatalogStorefrontRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def handle_page(request: Request) -> Response:
            try:
                return await handle(request)
            except RequestValidationError as exc:
                if self.name == "storefront_collection_products" and any(
                    error["loc"][:1] == ("path",) for error in exc.errors()
                ):
                    return _storefront_error(request, "Không tìm thấy bộ sưu tập", 404)
                errors = schemas.field_errors(exc)
                invalid_query = (
                    "Bộ lọc không hợp lệ" if self.name == "storefront_category_products" else "Truy vấn không hợp lệ"
                )
                return _storefront_error(request, invalid_query, 400, errors=errors)
            except schemas.CatalogError as exc:
                return _storefront_error(request, exc.message, exc.status)

        return handle_page


storefront_router = APIRouter(prefix="/api/v1/catalog", route_class=CatalogStorefrontRoute)


@storefront_router.get("/categories/{category_key}/products", response_class=HTMLResponse)
# UC-10 Xem sản phẩm theo danh mục — Luồng chính, lọc, sắp xếp và phân trang (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_category_products(
    request: Request,
    params: Annotated[schemas.CategoryProductsParams, Path()],
    query: Annotated[schemas.ProductListQuery, Query()],
    catalog: CatalogServiceDep,
) -> Response:
    context = await catalog.list_category_products(params.category_key, query)
    return templates.TemplateResponse(
        request, "catalog/category_products.html", context, headers=_CATALOG_CACHE,
    )


@storefront_router.get("/collections/{collection_key}/products", response_class=HTMLResponse)
# UC-10 Xem sản phẩm theo danh mục — Duyệt sản phẩm theo bộ sưu tập (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_collection_products(
    request: Request,
    params: Annotated[schemas.CollectionProductsParams, Path()],
    query: Annotated[schemas.CollectionProductListQuery, Query()],
    catalog: CatalogServiceDep,
) -> Response:
    context = await catalog.list_collection_products(params.collection_key, query)
    return templates.TemplateResponse(
        request, "catalog/collection_products.html", context, headers=_CATALOG_CACHE,
    )


@storefront_router.get("/accessories", response_class=HTMLResponse)
# UC-10 Xem sản phẩm theo danh mục — Duyệt sản phẩm theo nhóm phụ kiện (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_accessories(
    request: Request, query: Annotated[schemas.AccessoryListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    context = await catalog.list_accessories(query)
    return templates.TemplateResponse(
        request, "catalog/accessories.html", context, headers=_CATALOG_CACHE,
    )


@storefront_router.get("/search", response_class=HTMLResponse)
# UC-11 Tìm kiếm sản phẩm — Luồng chính, xử lý từ khóa và bộ lọc (specs/use-cases/catalog/UC-11-search-products.md)
async def storefront_search(
    request: Request, query: Annotated[schemas.SearchQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    context = await catalog.search_products(query)
    return templates.TemplateResponse(
        request, "catalog/search.html", context, headers=_CATALOG_CACHE,
    )


async def _render_info_page(
    request: Request, catalog: CatalogService, slug: schemas.InfoPageSlug,
) -> Response:
    is_htmx = request.headers.get("HX-Request") == "true"
    template = "catalog/info/_fragment.html" if is_htmx else "catalog/info_page.html"
    return templates.TemplateResponse(
        request,
        template,
        {"page": await catalog.get_info_page(slug), "is_htmx": is_htmx},
        headers=_CATALOG_CACHE | {"Vary": "HX-Request"},
    )


@router.get("/api/v1/about", response_class=HTMLResponse)
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_about(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "about")


@router.get("/api/v1/policy", response_class=HTMLResponse)
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_policy(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "policy")


@router.get("/api/v1/faq", response_class=HTMLResponse)
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_faq(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "faq")


router.include_router(storefront_router)
