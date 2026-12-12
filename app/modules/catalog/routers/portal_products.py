"""Trang HTML quản lý catalog của nhân viên."""

from collections.abc import Awaitable, Callable
from functools import partial
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.modules.catalog import schemas
from app.modules.catalog.service import CatalogService

from ._dependencies import _CatalogServiceDep
from ._portal import _CatalogStaffRoute, _FormModel, _employee, _submit, _page

router = APIRouter(
    prefix="/portal/catalog/products",
    tags=["catalog:staff"],
    dependencies=[Depends(_employee)],
    route_class=_CatalogStaffRoute,
    default_response_class=HTMLResponse,
)


def _edit_url(request: Request, product_key: UUID) -> str:
    return request.url_for("staff_product_edit", product_key=product_key).path


async def _submit_editor(
    submission: schemas.StaffSubmission,
    request: Request,
    catalog: CatalogService,
    product_key: UUID,
    model: type[_FormModel],
    save: Callable[[_FormModel], Awaitable[Any]],
    section: str,
    *,
    repeated: tuple[str, ...] = (),
) -> Response:
    return await _submit(
        submission, request, model, save, _edit_url(request, product_key),
        page="portal/products/edit", load=partial(catalog.get_product_editor, product_key),
        section=section, repeated=repeated,
    )


@router.get("")
# UC-14 Quản lý sản phẩm — Tìm kiếm, lọc và phân trang danh sách (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_products(
    request: Request, query: Annotated[schemas.StaffProductListQuery, Query()], catalog: _CatalogServiceDep,
) -> Response:
    return await _page(request, "portal/products/products", catalog.list_staff_products(query))


@router.get("/new")
# UC-14 Quản lý sản phẩm — Bước 2–3, mở form chọn danh mục và size (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new(request: Request, catalog: _CatalogServiceDep) -> Response:
    return await _page(request, "portal/products/edit", catalog.get_new_product_page())


@router.post("/new")
# UC-14 Quản lý sản phẩm — Bước 4–6, tạo sản phẩm với size và giá bán tương ứng (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_create(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, catalog: _CatalogServiceDep,
) -> Response:
    return await _submit(
        submission, request, schemas.ProductCreate, catalog.create_product,
        lambda key: _edit_url(request, key) + "?product_created=1",
        page="portal/products/edit", load=catalog.get_new_product_page, section="product",
        repeated=("size_key",), load_sizes=catalog.get_product_size_options,
    )


@router.get("/new/sizes")
# UC-14 Quản lý sản phẩm — Bước 3, tải tùy chọn size và ô giá theo danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new_sizes(
    request: Request, query: Annotated[schemas.ProductSizeOptionsQuery, Query()], catalog: _CatalogServiceDep,
) -> Response:
    return await _page(request, "portal/products/_product_size_options", catalog.get_product_size_options(query.category_key))


@router.get("/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Mở trang chỉnh sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_edit(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: _CatalogServiceDep,
) -> Response:
    return await _page(request, "portal/products/edit", catalog.get_product_editor(params.product_key))


@router.post("/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Luồng 2a, lưu thông tin và kiểm tra đổi danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_update(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: _CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        submission, request, catalog, params.product_key, schemas.ProductUpdate,
        partial(catalog.update_product, params.product_key), "product",
    )


@router.post("/{product_key}/status")
# UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_status(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: _CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        submission, request, catalog, params.product_key, schemas.ProductStatusForm,
        partial(catalog.change_product_status, params.product_key), "status",
    )


@router.post("/{product_key}/gallery")
# UC-14 Quản lý sản phẩm — Luồng 2d, lưu thứ tự bộ ảnh và ảnh đại diện (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_gallery(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: _CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        submission, request, catalog, params.product_key, schemas.GalleryForm,
        partial(catalog.replace_gallery, params.product_key), "gallery",
        repeated=("gallery_key", "order_no", "upload_order_no"),
    )


@router.post("/{product_key}/variants")
# UC-15 Quản lý biến thể theo size — Main Flow, 5a, 5b, E1, E7; giá theo UC-16 E1 (specs/use-cases/catalog/UC-15-manage-variants.md)
async def staff_variants_create(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: _CatalogServiceDep,
) -> Response:
    product_key = params.product_key
    edit_url = _edit_url(request, product_key)

    def destination(counts: tuple[int, int, int]) -> str:
        created, skipped, updated = counts
        query = urlencode({"created": created, "skipped": skipped, "updated": updated})
        return f"{edit_url}?{query}#product-variants"

    return await _submit(
        submission, request, schemas.VariantBatchSubmission, partial(catalog.create_variants, product_key), destination,
        page="portal/products/edit", load=partial(catalog.get_product_editor, product_key), section="variants",
        repeated=("size_key",),
    )
