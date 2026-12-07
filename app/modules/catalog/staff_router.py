"""Trang HTML quản lý catalog của nhân viên."""

import logging
from collections.abc import Awaitable, Callable
from functools import partial
from itertools import zip_longest
from typing import Annotated, Any, TypeVar
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import FormData
from starlette.exceptions import HTTPException

from app.config.settings import Config
from app.error.exceptions import SessionAccessError
from app.error.handlers import register_validation_page, request_validation_error
from app.modules.identity.facade import Role
from app.security.session import require_roles
from app.shared.web.rendering import templates

from . import schemas
from .router import CatalogServiceDep
from .service import NOTICE, CatalogService

logger = logging.getLogger(__name__)
_STAFF_HEADERS = {
    "Cache-Control": "no-store",
    "Vary": "HX-Request",
    "Referrer-Policy": "strict-origin",
}
_GALLERY_FIELDS = ("gallery_key", "image_url", "order_no")
_require_employee = require_roles(Role.EMPLOYEE)
FormModel = TypeVar("FormModel", bound=BaseModel)


def _render(
    request: Request, page: str, context: dict[str, Any], status: int = 200,
) -> Response:
    active_nav = request.path_params.get("kind")
    if active_nav not in ("categories", "collections"):
        active_nav = "products"
    return templates.TemplateResponse(
        request,
        f"catalog/staff/{page}.html",
        {"demo": Config.CATALOG_DEMO, "notice": NOTICE, "active_nav": active_nav, **context},
        status_code=status,
        headers=_STAFF_HEADERS,
    )


def _redirect(request: Request, destination: str) -> Response:
    if request.headers.get("HX-Request") == "true":
        return Response(headers={**_STAFF_HEADERS, "HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


class CatalogStaffRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def staff_response(request: Request) -> Response:
            try:
                return await handler(request)
            except SessionAccessError as exc:
                if exc.status_code == 401:
                    login = request.url_for("portal_login").path
                    if request.method == "GET":
                        return _redirect(request, login)
                    return _render(request, "unauthorized", {"login": login}, 401)
                return _render(request, "error", {
                    "message": "Chức năng chỉ dành cho Nhân viên",
                }, 403)
            except RequestValidationError as exc:
                locations = {tuple(error["loc"][:2]) for error in exc.errors()}
                if ("path", "kind") in locations:
                    return await request_validation_error(request, exc)
                if any(location[0] == "path" for location in locations):
                    return _render(request, "error", {"message": "Khóa không hợp lệ"}, 400)
                errors = schemas.field_errors(exc)
                return _render(request, "error", {"message": "Bộ lọc không hợp lệ", "errors": errors}, 400)

        return staff_response


async def employee(request: Request) -> None:
    if not Config.CATALOG_DEMO:
        await _require_employee(request)


router = APIRouter(
    prefix="/api/v1/catalog/staff",
    tags=["catalog:staff"],
    dependencies=[Depends(employee)],
    route_class=CatalogStaffRoute,
    default_response_class=HTMLResponse,
)


async def _page(request: Request, page: str, load: Awaitable[dict[str, Any]]) -> Response:
    try:
        return _render(request, page, await load)
    except schemas.CatalogError as exc:
        return _render(request, "error", {"message": exc.message}, exc.status)
    except SQLAlchemyError:
        logger.exception("Catalog database read failed")
        return _render(request, "error", {"message": "Không tải được sản phẩm, vui lòng thử lại"}, 503)


def _gallery_values(form: FormData) -> dict[str, list[str]]:
    grouped = {key: form.getlist(key) for key in _GALLERY_FIELDS}
    row_count = len(grouped["order_no"])
    if all(len(grouped[key]) in (0, row_count) for key in _GALLERY_FIELDS[:-1]):
        return grouped

    # Khi field tùy chọn bị bỏ qua, order_no kết thúc một dòng trên form.
    ordered: dict[str, list[str]] = {key: [] for key in _GALLERY_FIELDS}
    row: dict[str, str] = {}
    for key, value in form.multi_items():
        if key == "order_no":
            if not row:
                return grouped
            row[key] = value
            for column in _GALLERY_FIELDS:
                ordered[column].append(row.get(column, ""))
            row.clear()
        elif key in row:
            return grouped
        elif key in ordered:
            row[key] = value
    return grouped if row else ordered


async def _submit(
    request: Request,
    model: type[FormModel],
    save: Callable[[FormModel], Awaitable[Any]],
    destination: str | Callable[[Any], str],
    *,
    page: str,
    load: Callable[[], Awaitable[dict[str, Any]]],
    section: str,
    item_key: UUID | None = None,
    repeated: tuple[str, ...] = (),
    missing_destination: str | None = None,
    redirect_303: bool = False,
) -> Response:
    form = FormData()
    values: dict[str, Any] = {}
    errors: dict[str, str] = {}
    message = None
    status = 400
    try:
        async with request.form() as submitted:
            form = FormData((key, value) for key, value in submitted.multi_items() if isinstance(value, str))
            values = dict(form)
            values.update(_gallery_values(form) if section == "gallery" else {
                key: form.getlist(key) for key in repeated
            })
            uploads = [(key, value) for key, value in submitted.multi_items() if not isinstance(value, str)]
            if issubclass(model, schemas.CollectionForm):
                if values.get("banner_image") == "":
                    values.pop("banner_image")
                if uploads:
                    if len(uploads) != 1 or uploads[0][0] != "banner_image":
                        raise schemas.CatalogError("Tệp tải lên không hợp lệ")
                    if uploads[0][1].filename:
                        values["banner_image"] = uploads[0][1]
            elif uploads:
                raise schemas.CatalogError("Chỉ nhận trường văn bản; gallery nhận URL ảnh")
            result = await save(model.model_validate(values))
        target = destination(result) if callable(destination) else destination + "?saved=1"
        if redirect_303:
            return RedirectResponse(target, status_code=303, headers=_STAFF_HEADERS)
        return _redirect(request, target)
    except ValidationError as exc:
        errors = schemas.field_errors(exc)
        if model in (schemas.VariantBatchForm, schemas.ProductCreate) and not values.get("size_key"):
            errors["size_key"] = "Vui lòng chọn ít nhất một size"
        if issubclass(model, schemas.TaxonomyNameForm) and "name" in errors:
            errors["name"] = "Tên không được để trống"
        if model is schemas.ProductCreate and not values.get("gender_key"):
            errors["gender_key"] = "Vui lòng chọn giới tính"
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
        message = "Dữ liệu biểu mẫu không hợp lệ"
    except schemas.CatalogError as exc:
        message, status = exc.message, exc.status
        if issubclass(model, schemas.TaxonomyNameForm) and message in {
            "Tên đã tồn tại", "Tên vượt quá độ dài cho phép",
        }:
            errors["name"], message = message, None
    except SQLAlchemyError:
        logger.exception("Catalog database write failed")
        message, status = "Không thể lưu dữ liệu, vui lòng thử lại.", 503

    failed_context = {"message": message, "errors": errors, "submitted": form.multi_items()}
    try:
        context = await load()
    except schemas.CatalogError as exc:
        if missing_destination and exc.status == 404:
            return _redirect(request, missing_destination)
        return _render(request, "error", failed_context, status)
    except SQLAlchemyError:
        return _render(request, "error", failed_context, status)
    if item_key is not None:
        rows, key_field = (context["items"], "key") if page == "taxonomy" else (context["variants"], "variant_key")
        if not any(str(row[key_field]) == str(item_key) for row in rows):
            return _render(request, "error", failed_context, status)

    context.update(
        message=message, errors=errors, form=form, form_section=section, form_item_key=item_key,
    )
    if section == "gallery":
        context["submitted_gallery"] = list(zip_longest(
            *(values.get(key, []) for key in _GALLERY_FIELDS),
            fillvalue="",
        ))
    if section == "size-prices":
        context["submitted_prices"] = list(zip_longest(
            form.getlist("size_key"), form.getlist("sell_price"), fillvalue="",
        ))
    return _render(request, page, context, status)


def _edit_url(request: Request, product_key: UUID) -> str:
    return request.url_for("staff_product_edit", product_key=product_key).path


async def _submit_editor(
    request: Request,
    catalog: CatalogService,
    product_key: UUID,
    model: type[FormModel],
    save: Callable[[FormModel], Awaitable[Any]],
    section: str,
    *,
    item_key: UUID | None = None,
    repeated: tuple[str, ...] = (),
    destination: str | None = None,
) -> Response:
    return await _submit(
        request, model, save, destination or _edit_url(request, product_key),
        page="edit", load=partial(catalog.get_product_editor, product_key),
        section=section, item_key=item_key, repeated=repeated,
    )


@router.get("/products")
# UC-14 Quản lý sản phẩm — Tìm kiếm, lọc và phân trang danh sách (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_products(
    request: Request, query: Annotated[schemas.StaffProductListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "products", catalog.list_staff_products(query))


@router.get("/products/new")
# UC-14 Quản lý sản phẩm — Mở form thêm sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _page(request, "edit", catalog.get_new_product_page())


@router.post("/products/new")
# UC-14 Quản lý sản phẩm — Thêm sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_create(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _submit(
        request, schemas.ProductCreate, catalog.create_product,
        lambda key: _edit_url(request, key) + "?product_created=1",
        page="edit", load=catalog.get_new_product_page, section="product",
        repeated=("size_key", "image_url"),
    )


@router.get("/products/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Mở trang chỉnh sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_edit(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "edit", catalog.get_product_editor(params.product_key))


@router.post("/products/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Lưu thông tin sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_update(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.ProductUpdate,
        partial(catalog.update_product, params.product_key), "product",
    )


@router.post("/products/{product_key}/status")
# UC-14 Quản lý sản phẩm — Đổi trạng thái kinh doanh (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_status(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.ProductStatusForm,
        partial(catalog.change_product_status, params.product_key), "status",
    )


@router.post("/products/{product_key}/delete")
# UC-14 Quản lý sản phẩm — Xóa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_delete(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.ConfirmForm,
        partial(catalog.delete_product, params.product_key), "delete",
        destination=request.url_for("staff_products").path,
    )


@router.post("/products/{product_key}/gallery")
# UC-14 Quản lý sản phẩm — Quản lý gallery và ảnh đại diện (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_gallery(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.GalleryForm,
        partial(catalog.replace_gallery, params.product_key), "gallery",
    )


@router.post("/products/{product_key}/variants")
# UC-15 Quản lý biến thể theo size — Tạo biến thể theo size (specs/use-cases/catalog/UC-15-manage-variants.md)
async def staff_variants_create(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    product_key = params.product_key
    edit_url = _edit_url(request, product_key)

    def destination(counts: tuple[int, int]) -> str:
        created, skipped = counts
        query = urlencode({"created": created, "skipped": skipped})
        return f"{edit_url}?{query}#product-variants"

    return await _submit(
        request, schemas.VariantBatchForm, partial(catalog.create_variants, product_key), destination,
        page="edit", load=partial(catalog.get_product_editor, product_key), section="variants",
        repeated=("size_key",),
    )


@router.post("/products/{product_key}/variants/{variant_key}/delete")
# UC-15 Quản lý biến thể theo size — Xóa biến thể (specs/use-cases/catalog/UC-15-manage-variants.md)
async def staff_variant_delete(
    request: Request, params: Annotated[schemas.VariantParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.ConfirmForm,
        partial(catalog.delete_variant, params.product_key, params.variant_key), "variant-delete",
        item_key=params.variant_key,
    )


@router.post("/products/{product_key}/size-prices")
# UC-16 Quản lý giá bán theo size — Lưu bảng giá theo size (specs/use-cases/catalog/UC-16-manage-size-prices.md)
async def staff_size_prices(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.SizePriceForm,
        partial(catalog.set_size_prices, params.product_key), "size-prices",
        repeated=("size_key", "sell_price"),
    )


def _category_query_string(query: schemas.TaxonomyListQuery, **changes: Any) -> str:
    fields = {**query.model_dump(exclude={"source"}, exclude_defaults=True), **changes}
    return urlencode({key: value for key, value in fields.items() if value is not None and value != ""})


def _category_url(request: Request, query: schemas.TaxonomyListQuery, **changes: Any) -> str:
    index = request.url_for("staff_taxonomy", kind="categories").path
    query_string = _category_query_string(query, **changes)
    return f"{index}?{query_string}" if query_string else index


async def _category_page(
    request: Request, catalog: CatalogService, query: schemas.TaxonomyListQuery, *, require_category: bool = False,
) -> dict[str, Any]:
    context = await catalog.get_taxonomy_page("categories", query, require_category=require_category)
    selected = context["selected_category"]
    current = query.model_copy(update={"category_key": selected["key"] if selected else None, "page": context["page"]})
    context["category_url"] = partial(_category_url, request, current)
    context["category_query_string"] = _category_query_string(current)
    return context


@router.get("/taxonomy/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 2 và luồng 2a/2c, xem hai khung danh mục hoặc danh sách bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy(
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    load = (
        _category_page(request, catalog, query) if params.kind == "categories"
        else catalog.get_taxonomy_page(params.kind, query)
    )
    return await _page(request, "taxonomy", load)


@router.post("/taxonomy/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 3–6, tạo mục và mở mục vừa tạo (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_create(
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if params.kind == "categories":
        return await _submit(
            request, schemas.CategoryCreateForm, partial(catalog.create_taxonomy, params.kind),
            lambda key: _category_url(request, query, category_key=key, page=1, created=1),
            page="taxonomy", load=partial(_category_page, request, catalog, query), section="create",
            redirect_303=True, repeated=("product_key",),
        )
    return await _submit(
        request, schemas.CollectionCreateForm, partial(catalog.create_taxonomy, params.kind),
        lambda key: request.url_for("staff_taxonomy_detail", kind=params.kind, key=key).path + "?created=1",
        page="taxonomy", load=partial(catalog.get_taxonomy_page, params.kind), section="create", redirect_303=True,
        repeated=("product_key",),
    )


@router.post("/taxonomy/collections/home-order", name="staff_collection_home_order")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2b, nhận danh sách và chuyển về tab Bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_collection_home_order(request: Request, catalog: CatalogServiceDep) -> Response:
    destination = request.url_for("staff_taxonomy", kind="collections").path
    feedback = {"saved": "1"}
    try:
        media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if media_type not in {"", "application/x-www-form-urlencoded", "multipart/form-data"}:
            raise schemas.CatalogError("Dữ liệu biểu mẫu không hợp lệ")
        async with request.form() as form:
            body = schemas.CollectionHomeOrderForm.model_validate({"collection_key": form.getlist("collection_key")})
        await catalog.set_collection_home_order(body.collection_key)
    except ValidationError as exc:
        kinds = {error["type"] for error in exc.errors()}
        code = "too_many" if "too_long" in kinds else "duplicate" if "catalog_collection_home_duplicate" in kinds else "invalid"
        feedback = {"home_order_error": code}
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
        feedback = {"home_order_error": "invalid"}
    except schemas.CatalogError as exc:
        feedback = {"home_order_error": "not_found" if exc.status == 404 else "invalid"}
    return RedirectResponse(f"{destination}?{urlencode(feedback)}", status_code=303, headers=_STAFF_HEADERS)


@router.post("/taxonomy/{kind}/{key}/edit")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3a, sửa mục và giữ bộ lọc khi quay lại (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_edit(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyEditQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if params.kind == "categories":
        changes = {"category_key": params.key}
        if query.source == "detail":
            changes.update(q="", product_q=query.product_q or query.q)
        category_query = query.model_copy(update=changes)
        return await _submit(
            request, schemas.TaxonomyNameForm, partial(catalog.rename_taxonomy, params.kind, params.key),
            lambda _: _category_url(request, category_query, saved=1),
            page="taxonomy", load=partial(_category_page, request, catalog, category_query),
            section="edit", item_key=params.key,
        )
    if query.source == "detail":
        page = "taxonomy_detail"
        load = partial(catalog.get_taxonomy_detail, params.kind, params.key, query)
        path = request.url_for("staff_taxonomy_detail", kind=params.kind, key=params.key).path
        filters = {"q": query.q, "page": query.page}
    else:
        page = "taxonomy"
        load = partial(catalog.get_taxonomy_page, params.kind, query)
        path = request.url_for("staff_taxonomy", kind=params.kind).path
        filters = {"q": query.q, "sort": query.sort or "name_asc"}
    return await _submit(
        request, schemas.CollectionForm, partial(catalog.rename_taxonomy, params.kind, params.key),
        lambda _: f"{path}?{urlencode({**filters, 'saved': 1})}",
        page=page, load=load, section="edit", item_key=params.key if page == "taxonomy" else None,
    )


@router.post("/taxonomy/{kind}/{key}/delete")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3b, xác nhận xóa mục và tải lại danh sách (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_delete(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if params.kind == "categories":
        category_query = query.model_copy(update={"category_key": params.key})
        return await _submit(
            request, schemas.ConfirmForm, partial(catalog.delete_taxonomy, params.kind, params.key),
            lambda _: _category_url(request, query, category_key=None, page=1, deleted=1),
            page="taxonomy", load=partial(_category_page, request, catalog, category_query),
            section="delete", item_key=params.key,
        )
    return await _submit(
        request, schemas.ConfirmForm, partial(catalog.delete_taxonomy, params.kind, params.key),
        request.url_for("staff_taxonomy", kind=params.kind).path,
        page="taxonomy", load=partial(catalog.get_taxonomy_page, params.kind),
        section="delete", item_key=params.key,
    )


@router.get("/taxonomy/{kind}/{key}")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2c, chuyển URL danh mục cũ hoặc mở chi tiết bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_detail(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if params.kind == "categories":
        destination = _category_url(
            request, query, category_key=params.key, q="", product_q=query.product_q or query.q, page=query.page,
        )
        return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)
    return await _page(request, "taxonomy_detail", catalog.get_taxonomy_detail(params.kind, params.key, query))


@router.get("/taxonomy/{kind}/{key}/candidates")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d.1, tải ngăn chọn sản phẩm (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_candidates(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyCandidatesQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    try:
        return _render(request, "_taxonomy_candidates", await catalog.get_taxonomy_candidates(params.kind, params.key, query))
    except schemas.CatalogError as exc:
        return _render(request, "_taxonomy_candidates", {"message": exc.message}, exc.status)


async def _submit_membership(
    request: Request, params: schemas.TaxonomyItemParams, query: schemas.TaxonomyListQuery,
    catalog: CatalogService, *, remove: bool,
) -> Response:
    save = catalog.remove_taxonomy_products if remove else catalog.add_taxonomy_products
    model = schemas.TaxonomyProductsRemoveForm if remove else schemas.TaxonomyProductsForm
    feedback = "removed" if remove else "added"
    if params.kind == "categories":
        category_query = query.model_copy(update={"category_key": params.key})
        return await _submit(
            request, model, partial(save, params.kind, params.key),
            lambda count: _category_url(request, category_query, **{feedback: count}),
            page="taxonomy", load=partial(_category_page, request, catalog, category_query, require_category=True),
            section="membership", repeated=("product_key",),
            missing_destination=_category_url(request, query, category_key=None, page=1, missing=1),
        )
    detail = request.url_for("staff_taxonomy_detail", kind=params.kind, key=params.key).path
    index = request.url_for("staff_taxonomy", kind=params.kind).path

    def destination(count: int) -> str:
        return f"{detail}?{urlencode({feedback: count, 'q': query.q, 'page': query.page})}"

    return await _submit(
        request, model, partial(save, params.kind, params.key), destination,
        page="taxonomy_detail", load=partial(catalog.get_taxonomy_detail, params.kind, params.key, query),
        section="membership", repeated=("product_key",), missing_destination=f"{index}?missing=1",
    )


@router.post("/taxonomy/{kind}/{key}/products")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, thêm sản phẩm và quay lại mục đang mở (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_add(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_membership(request, params, query, catalog, remove=False)


@router.post("/taxonomy/{kind}/{key}/products/remove")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2e, gỡ sản phẩm đã chọn và quay lại mục đang mở (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_remove(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_membership(request, params, query, catalog, remove=True)


for route_name in (
    "staff_taxonomy", "staff_taxonomy_create", "staff_taxonomy_edit", "staff_taxonomy_delete",
    "staff_taxonomy_detail", "staff_taxonomy_candidates", "staff_taxonomy_products_add",
    "staff_taxonomy_products_remove",
):
    register_validation_page(route_name, "Không tìm thấy trang", "Không tìm thấy loại phân loại")
