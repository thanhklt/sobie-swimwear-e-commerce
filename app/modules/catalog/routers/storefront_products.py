from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, Response
from fastapi.routing import APIRoute

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import register_validation_page, render_not_found_page
from app.modules.catalog import schemas
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.schemas import ProductDetailParams
from app.modules.catalog.services import browse as browse_service
from app.modules.catalog.services import product_detail as product_detail_service
from app.modules.identity import facade as identity_facade
from app.modules.identity.facade import Role
from app.modules.shopping import facade as shopping_facade
from app.shared.web.rendering import templates

from ._headers import _CATALOG_CACHE, _NO_STORE
from ._validation import _field_errors

_PRODUCT_NOT_FOUND = ("Không tìm thấy sản phẩm", "Sản phẩm đã ngừng bán hoặc không tồn tại.")

register_validation_page("storefront_product_detail", *_PRODUCT_NOT_FOUND)


def _storefront_error(
    request: Request, message: str, status: int, *, errors: dict[str, str] | None = None,
) -> Response:
    return templates.TemplateResponse(
        request,
        "catalog/storefront/pages/info_page.html",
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
                errors = _field_errors(exc)
                return _storefront_error(request, "Truy vấn không hợp lệ", 400, errors=errors)
            except CatalogError as exc:
                return _storefront_error(request, exc.message, exc.status)

        return handle_page


router = APIRouter(prefix="/products", tags=["catalog:storefront"])


@router.get(
    "/{product_id}", response_class=HTMLResponse,
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-12 Xem chi tiết sản phẩm — Main 1–2; 2a, 2b, 2c; E1 (specs/use-cases/catalog/UC-12-view-product-detail.md)
async def storefront_product_detail(
    request: Request, params: Annotated[ProductDetailParams, Path()], session_factory: SessionFactoryDep,
) -> Response:
    product_id = params.product_id
    product = await product_detail_service.get_product_detail(session_factory, product_id)
    if product is None:
        return await render_not_found_page(request, *_PRODUCT_NOT_FOUND)

    actor = request.state.auth_session
    is_customer = actor is not None and actor.role == Role.CUSTOMER
    liked = False
    if is_customer:
        liked = await shopping_facade.is_product_liked(session_factory, actor.account_key, product.key)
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
        request, "catalog/storefront/products/product_detail.html",
        {"product": product, "page_data": page_data},
        headers=_NO_STORE,
    )


# Chỉ trang tìm kiếm chuyển lỗi bộ lọc thành HTML 400.
router.route_class = CatalogStorefrontRoute


@router.get(
    "", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
# UC-11 Tìm kiếm sản phẩm — Tìm theo từ khóa, lọc theo tên hoặc hạng tuần, sắp xếp và phân trang (specs/use-cases/catalog/UC-11-search-products.md)
# UC-10 Xem sản phẩm theo danh mục — Duyệt danh mục và bộ sưu tập qua query (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_search(
    request: Request, query: Annotated[schemas.SearchQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    context = await browse_service.search_products(session_factory, query)
    return templates.TemplateResponse(
        request, "catalog/storefront/products/search.html", context, headers=_CATALOG_CACHE,
    )
