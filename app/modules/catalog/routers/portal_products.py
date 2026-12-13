"""Trang HTML quản lý catalog của nhân viên."""

from collections.abc import Awaitable, Callable
from functools import partial
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.modules.catalog import schemas
from app.modules.catalog.services import products as products_service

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


async def _workspace(session_factory: SessionFactoryDep, query: schemas.StaffProductListQuery,
                     product_key: UUID | None = None) -> dict:
    context = await products_service.list_staff_products(session_factory, query)
    if product_key is None and context["items"]:
        product_key = context["items"][0]["product_key"]
    if product_key:
        context.update(await products_service.get_product_editor(session_factory, product_key))
    return context


async def _submit_editor(
    submission: schemas.StaffSubmission,
    request: Request,
    session_factory: SessionFactoryDep,
    product_key: UUID,
    query: schemas.StaffProductListQuery,
    model: type[_FormModel],
    save: Callable[[_FormModel], Awaitable[Any]],
    section: str,
    *,
    repeated: tuple[str, ...] = (),
) -> Response:
    return await _submit(
        submission, request, model, save,
        lambda _: _edit_url(request, product_key) + "?" + urlencode({
            **query.model_dump(exclude_defaults=True), "tab": section, "saved": 1,
        }),
        page="portal/products/list", load=partial(_workspace, session_factory, query, product_key),
        section=section, repeated=repeated,
    )


@router.get("")
# UC-14 Quản lý sản phẩm — Tìm kiếm, lọc và phân trang danh sách (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_products(
    request: Request, query: Annotated[schemas.StaffProductListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    return await _page(request, "portal/products/list", _workspace(session_factory, query))


@router.get("/new")
# UC-14 Quản lý sản phẩm — Bước 2–3, mở form chọn danh mục và size (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new(request: Request, session_factory: SessionFactoryDep) -> Response:
    return await _page(request, "portal/products/form", products_service.get_new_product_page(session_factory))


@router.post("/new")
# UC-14 Quản lý sản phẩm — Bước 4–6, tạo sản phẩm với size và giá bán tương ứng (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_create(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, session_factory: SessionFactoryDep,
) -> Response:
    return await _submit(
        submission, request, schemas.ProductCreate, partial(products_service.create_product, session_factory),
        lambda key: _edit_url(request, key) + "?product_created=1",
        page="portal/products/form", load=partial(products_service.get_new_product_page, session_factory), section="product",
        repeated=("size_key",), load_sizes=partial(products_service.get_product_size_options, session_factory),
    )


@router.get("/new/sizes")
# UC-14 Quản lý sản phẩm — Bước 3, tải tùy chọn size và ô giá theo danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new_sizes(
    request: Request, query: Annotated[schemas.ProductSizeOptionsQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    return await _page(request, "portal/products/_product_size_options", products_service.get_product_size_options(session_factory, query.category_key))


@router.get("/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Mở trang chỉnh sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_edit(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], session_factory: SessionFactoryDep,
    query: Annotated[schemas.StaffProductListQuery, Query()],
) -> Response:
    return await _page(request, "portal/products/list", _workspace(session_factory, query, params.product_key))


@router.post("/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Luồng 2a, lưu thông tin và kiểm tra đổi danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_update(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], session_factory: SessionFactoryDep,
    query: Annotated[schemas.StaffProductListQuery, Query()],
) -> Response:
    return await _submit_editor(
        submission, request, session_factory, params.product_key, query, schemas.ProductUpdate,
        partial(products_service.update_product, session_factory, params.product_key), "product",
    )


@router.post("/{product_key}/status")
# UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_status(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], session_factory: SessionFactoryDep,
    query: Annotated[schemas.StaffProductListQuery, Query()],
) -> Response:
    return await _submit_editor(
        submission, request, session_factory, params.product_key, query, schemas.ProductStatusForm,
        partial(products_service.change_product_status, session_factory, params.product_key), "status",
    )


@router.post("/{product_key}/gallery")
# UC-14 Quản lý sản phẩm — Luồng 2d, lưu thứ tự bộ ảnh và ảnh đại diện (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_gallery(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], session_factory: SessionFactoryDep,
    query: Annotated[schemas.StaffProductListQuery, Query()],
) -> Response:
    return await _submit_editor(
        submission, request, session_factory, params.product_key, query, schemas.GalleryForm,
        partial(products_service.replace_gallery, session_factory, params.product_key), "gallery",
        repeated=("gallery_key", "order_no", "upload_order_no"),
    )


@router.post("/{product_key}/variants")
# UC-15 Quản lý biến thể theo size — Main Flow, 5a, 5b, E1, E7; giá theo UC-16 E1 (specs/use-cases/catalog/UC-15-manage-variants.md)
async def staff_variants_create(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], session_factory: SessionFactoryDep,
    query: Annotated[schemas.StaffProductListQuery, Query()],
) -> Response:
    product_key = params.product_key
    edit_url = _edit_url(request, product_key)

    def destination(counts: tuple[int, int, int]) -> str:
        created, skipped, updated = counts
        params = urlencode({
            **query.model_dump(exclude_defaults=True), "tab": "variants",
            "created": created, "skipped": skipped, "updated": updated,
        })
        return f"{edit_url}?{params}#product-variants"

    return await _submit(
        submission, request, schemas.VariantBatchSubmission, partial(products_service.create_variants, session_factory, product_key), destination,
        page="portal/products/list", load=partial(_workspace, session_factory, query, product_key), section="variants",
        repeated=("size_key",),
    )
