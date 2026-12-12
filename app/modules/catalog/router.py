"""Tầng Route của module catalog: nhận request, kiểm tra dữ liệu đầu vào, gọi service,
trả response.
Không gọi repository hoặc database trực tiếp.
"""

from typing import Annotated
from urllib.parse import urlencode, urlunsplit

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.routing import APIRoute

from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.catalog import schemas
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.schemas import ProductDetailParams
from app.modules.catalog.service import CatalogService
from app.modules.identity.facade import Role
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.shared.web.rendering import templates

router = APIRouter(tags=["catalog:storefront"])
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}
_PRODUCT_NOT_FOUND = ("Không tìm thấy sản phẩm", "Sản phẩm đã ngừng bán hoặc không tồn tại.")

register_validation_page("storefront_product_detail", *_PRODUCT_NOT_FOUND)


async def get_catalog_service(request: Request) -> CatalogService:
    return request.app.state.catalog


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


# UC-09 Xem trang chủ — Hiển thị trang chủ và xử lý lỗi tải dữ liệu (specs/use-cases/catalog/UC-09-view-home-page.md)
async def storefront_home(request: Request, catalog: CatalogService) -> Response:
    home_error = None
    try:
        home = await catalog.get_home_page()
    except schemas.CatalogError as exc:
        home = schemas.HomePage(categories=HOME_CATEGORY_TILES)
        home_error = exc.message
    return templates.TemplateResponse(
        request,
        "catalog/home.html",
        {"home": home, "home_error": home_error},
        headers={
            "Cache-Control": "private, no-cache",
            "Referrer-Policy": "strict-origin",
            "Vary": "Accept",
        },
    )


@router.get(
    "/", name="root",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def root(request: Request, catalog: CatalogServiceDep):
    if "text/html" in request.headers.get("accept", ""):
        return await storefront_home(request, catalog)
    return JSONResponse({"message": "Welcome to the Sobie Swimwear E-commerce API"}, headers={"Vary": "Accept"})


@router.get("/api/v1/catalog/navigation")
# UC-10 Xem sản phẩm theo danh mục — Bước 1, tải danh mục theo tên cho menu (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_navigation(request: Request, catalog: CatalogServiceDep) -> JSONResponse:
    groups = await catalog.get_navigation_groups()
    menus: dict[str, list[dict[str, str]]] = {"danh-muc": [], "bo-suu-tap": []}
    search_url = request.url_for("storefront_search")
    for group in groups:
        field = "category" if group.kind == "danh-muc" else "collection"
        url = search_url.include_query_params(**{field: group.name})
        menus[group.kind].append({"name": group.name, "url": urlunsplit(("", "", url.path, url.query, ""))})
    return JSONResponse(menus, headers=_NO_STORE)


@router.get(
    "/products/{product_id}", response_class=HTMLResponse,
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-12 Xem chi tiết sản phẩm — Main 1–2; 2a, 2b, 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
async def storefront_product_detail(
    request: Request, params: Annotated[ProductDetailParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    product_id = params.product_id
    product = await catalog.get_product_detail(product_id)
    if product is None:
        return await render_not_found_page(request, *_PRODUCT_NOT_FOUND)

    actor = request.state.auth_session
    is_customer = actor is not None and actor.role == Role.CUSTOMER
    liked = False
    if is_customer:
        shopping_sessions = request.app.state.shopping_session_factory
        liked = await shopping_facade.is_product_liked(shopping_sessions, actor.account_key, product.key)
    return_url = request.url_for("storefront_product_detail", product_id=product_id).path
    login_url = request.url_for("storefront_login").path + "?" + urlencode({"return_url": return_url})
    page_data = {
        "name": product.name,
        "category": product.category,
        "gender": product.gender,
        "images": product.images,
        "variants": [
            {"key": str(variant.key), "label": variant.size,
             "price": variant.price, "salePrice": variant.sale_price, "stockQuantity": variant.stock}
            for variant in product.variants
        ],
        "minimumPrice": product.minimum_price,
        "maximumPrice": product.maximum_price,
        "minimumSalePrice": product.minimum_sale_price,
        "maximumSalePrice": product.maximum_sale_price,
        "discountPercent": (
            format(product.discount_percent.normalize(), "f").replace(".", ",")
            if product.discount_percent is not None else None
        ),
        "isCustomer": is_customer,
        "cartUrl": request.url_for("cart_add").path,
        "liked": liked,
        "wishlistUrl": request.url_for("wishlist_like", product_id=product_id).path,
        "loginUrl": login_url,
    }
    return templates.TemplateResponse(
        request, "catalog/product_detail.html",
        {"product": product, "page_data": page_data},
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
                errors = schemas.field_errors(exc)
                return _storefront_error(request, "Truy vấn không hợp lệ", 400, errors=errors)
            except schemas.CatalogError as exc:
                return _storefront_error(request, exc.message, exc.status)

        return handle_page


storefront_router = APIRouter(prefix="/api/v1/catalog", route_class=CatalogStorefrontRoute)


@storefront_router.get(
    "/search", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-11 Tìm kiếm sản phẩm — Tìm theo từ khóa, lọc theo tên hoặc hạng tuần, sắp xếp và phân trang (specs/use-cases/catalog/UC-11-search-products.md)
# UC-10 Xem sản phẩm theo danh mục — Duyệt danh mục và bộ sưu tập qua query (specs/use-cases/catalog/UC-10-browse-category.md)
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


@router.get("/api/v1/about", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_about(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "about")


@router.get("/api/v1/policy", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_policy(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "policy")


@router.get("/api/v1/faq", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_faq(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "faq")


@router.get("/api/v1/size-guide", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ, bảng size — trang Bảng size (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_size_guide(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "size-guide")


router.include_router(storefront_router)
