"""Trang HTML quản lý catalog của nhân viên."""

import logging
from collections.abc import Awaitable, Callable
from functools import partial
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
        {"notice": NOTICE, "active_nav": active_nav, **context},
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
    load_sizes: Callable[[UUID | None], Awaitable[dict[str, Any]]] | None = None,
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
            values.update({key: form.getlist(key) for key in repeated})
            uploads = [(key, value) for key, value in submitted.multi_items() if not isinstance(value, str)]
            if issubclass(model, schemas.CollectionForm):
                if values.get("banner_image") == "":
                    values.pop("banner_image")
                if uploads:
                    if len(uploads) != 1 or uploads[0][0] != "banner_image":
                        raise schemas.CatalogError("Tệp tải lên không hợp lệ")
                    if uploads[0][1].filename:
                        values["banner_image"] = uploads[0][1]
            elif model in (schemas.ProductCreate, schemas.GalleryForm):
                if any(key != "gallery_image" for key, _ in uploads) or any(form.getlist("gallery_image")):
                    raise schemas.CatalogError("Tệp bộ ảnh không hợp lệ.")
                if any(form.getlist("image_url")):
                    raise schemas.CatalogError("Vui lòng chọn tệp ảnh sản phẩm để tải lên.")
                values["gallery_image"] = [upload for _, upload in uploads if upload.filename]
                if model is schemas.ProductCreate:
                    prices = {
                        key.removeprefix("sell_price_").lower(): value
                        for key, value in form.items() if key.startswith("sell_price_")
                    }
                    selected = {key.lower() for key in values["size_key"]}
                    if prices and not selected and load_sizes is not None:
                        category = schemas.ProductSizeOptionsQuery(category_key=values.get("category_key"))
                        options = await load_sizes(category.category_key)
                        if options["size_type"] == "FREE":
                            selected = {str(key) for key in options["sizes"]}
                    values["sell_prices"] = {key: prices[key] for key in selected & prices.keys()}
            elif uploads:
                raise schemas.CatalogError("Chỉ nhận trường văn bản.")
            result = await save(model.model_validate(values))
        target = destination(result) if callable(destination) else destination + "?saved=1"
        if redirect_303:
            return RedirectResponse(target, status_code=303, headers=_STAFF_HEADERS)
        return _redirect(request, target)
    except ValidationError as exc:
        errors = schemas.field_errors(exc)
        if model is schemas.VariantBatchForm and not values.get("size_key"):
            errors["size_key"] = "Vui lòng chọn ít nhất một size"
        if issubclass(model, schemas.TaxonomyNameForm) and "name" in errors:
            name = values.get("name", "")
            errors["name"] = "Tên không được để trống" if not name.strip() else "Tên vượt quá độ dài cho phép"
        if model is schemas.ProductCreate and not values.get("gender_key"):
            errors["gender_key"] = "Vui lòng chọn giới tính"
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
        message = "Dữ liệu biểu mẫu không hợp lệ"
    except schemas.CatalogError as exc:
        message, status, errors = exc.message, exc.status, exc.errors
        if issubclass(model, schemas.TaxonomyNameForm) and message in {
            "Tên đã tồn tại", "Tên vượt quá độ dài cho phép",
        }:
            errors["name"], message = message, None
        if model in (schemas.ProductCreate, schemas.ProductUpdate) and message in errors.values():
            message = None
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
        if not any(str(row["key"]) == str(item_key) for row in context["items"]):
            return _render(request, "error", failed_context, status)

    context.update(
        message=message, errors=errors, form=form, form_section=section, form_item_key=item_key,
    )
    if section == "gallery" and "gallery_key" in values and not context["locked"]:
        existing = {str(image.gallery_key): image for image in context["gallery"]}
        keys = values["gallery_key"]
        orders = values["order_no"]
        if len(keys) == len(orders) and len(set(keys)) == len(keys) and set(keys).issubset(existing):
            rows = list(zip(orders, keys, strict=True))
            try:
                rows.sort(key=lambda row: int(row[0]))
            except ValueError:
                pass
            context["submitted_gallery"] = [existing[key] for _, key in rows]
    if section in ("product", "gallery") and values.get("gallery_image"):
        context["select_gallery_images_again"] = True
    if load_sizes is not None and "category_key" in values:
        try:
            selected = schemas.ProductSizeOptionsQuery(category_key=values["category_key"])
            context.update(await load_sizes(selected.category_key))
        except (ValidationError, schemas.CatalogError):
            pass
    if section == "size-prices":
        context["submitted_prices"] = {
            key.lower(): (index, price)
            for index, (key, price) in enumerate(zip(form.getlist("size_key"), form.getlist("sell_price")))
        }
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
    repeated: tuple[str, ...] = (),
) -> Response:
    return await _submit(
        request, model, save, _edit_url(request, product_key),
        page="edit", load=partial(catalog.get_product_editor, product_key),
        section=section, repeated=repeated,
    )


@router.get("/products")
# UC-14 Quản lý sản phẩm — Tìm kiếm, lọc và phân trang danh sách (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_products(
    request: Request, query: Annotated[schemas.StaffProductListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "products", catalog.list_staff_products(query))


@router.get("/products/new")
# UC-14 Quản lý sản phẩm — Bước 2–3, mở form chọn danh mục và size (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _page(request, "edit", catalog.get_new_product_page())


@router.post("/products/new")
# UC-14 Quản lý sản phẩm — Bước 4–6, tạo sản phẩm với size và giá bán tương ứng (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_create(request: Request, catalog: CatalogServiceDep) -> Response:
    return await _submit(
        request, schemas.ProductCreate, catalog.create_product,
        lambda key: _edit_url(request, key) + "?product_created=1",
        page="edit", load=catalog.get_new_product_page, section="product",
        repeated=("size_key",), load_sizes=catalog.get_product_size_options,
    )


@router.get("/products/new/sizes")
# UC-14 Quản lý sản phẩm — Bước 3, tải tùy chọn size và ô giá theo danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_new_sizes(
    request: Request, query: Annotated[schemas.ProductSizeOptionsQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "_product_size_options", catalog.get_product_size_options(query.category_key))


@router.get("/products/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Mở trang chỉnh sửa sản phẩm (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_edit(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "edit", catalog.get_product_editor(params.product_key))


@router.post("/products/{product_key}/edit")
# UC-14 Quản lý sản phẩm — Luồng 2a, lưu thông tin và kiểm tra đổi danh mục (specs/use-cases/catalog/UC-14-manage-products.md)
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


@router.post("/products/{product_key}/gallery")
# UC-14 Quản lý sản phẩm — Luồng 2d, lưu thứ tự bộ ảnh và ảnh đại diện (specs/use-cases/catalog/UC-14-manage-products.md)
async def staff_product_gallery(
    request: Request, params: Annotated[schemas.ProductKeyParams, Path()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_editor(
        request, catalog, params.product_key, schemas.GalleryForm,
        partial(catalog.replace_gallery, params.product_key), "gallery",
        repeated=("gallery_key", "order_no", "upload_order_no"),
    )


@router.post("/products/{product_key}/variants")
# UC-15 Quản lý biến thể theo size — Tạo biến thể theo loại size của danh mục (specs/use-cases/catalog/UC-15-manage-variants.md)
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


def _taxonomy_selection_param(kind: schemas.TaxonomyKind) -> str:
    return "category_key" if kind == "categories" else "collection_key"


def _taxonomy_query_string(kind: schemas.TaxonomyKind, query: schemas.TaxonomyListQuery, **changes: Any) -> str:
    exclude = {"source", "collection_key", "collection_page", "home"} if kind == "categories" else {"source", "category_key"}
    fields = {**query.model_dump(exclude=exclude, exclude_defaults=True), **changes}
    return urlencode({key: value for key, value in fields.items() if value is not None and value != ""})


def _taxonomy_url(request: Request, kind: schemas.TaxonomyKind, query: schemas.TaxonomyListQuery, **changes: Any) -> str:
    index = request.url_for("staff_taxonomy", kind=kind).path
    query_string = _taxonomy_query_string(kind, query, **changes)
    return f"{index}?{query_string}" if query_string else index


async def _taxonomy_page(
    request: Request, catalog: CatalogService, kind: schemas.TaxonomyKind,
    query: schemas.TaxonomyListQuery, *, required_key: UUID | None = None,
) -> dict[str, Any]:
    context = await catalog.get_taxonomy_page(kind, query, required_key=required_key)
    selected = context.get("selected_item", context.get("selected_category"))
    changes = {_taxonomy_selection_param(kind): selected["key"] if selected else None, "page": context.get("page", 1)}
    if kind == "collections":
        changes["collection_page"] = context.get("collection_page", 1)
    current = query.model_copy(update=changes)
    context["selected_item"] = selected
    context["taxonomy_url"] = partial(_taxonomy_url, request, kind, current)
    context["taxonomy_query_string"] = _taxonomy_query_string(kind, current)
    return context


@router.get("/taxonomy/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 2 và luồng 2a/2c, xem hai khung danh mục và bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy(
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _page(request, "taxonomy", _taxonomy_page(request, catalog, params.kind, query))


@router.post("/taxonomy/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 3–6, tạo danh mục có loại size hoặc tạo bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_create(
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    model = schemas.CategoryCreateForm if params.kind == "categories" else schemas.CollectionCreateForm

    async def save(body: schemas.TaxonomyNameForm) -> schemas.TaxonomyListQuery:
        key = await catalog.create_taxonomy(params.kind, body)
        if params.kind == "collections":
            return await catalog.get_created_collection_query(key, query)
        return query.model_copy(update={"category_key": key, "page": 1})

    return await _submit(
        request, model, save,
        lambda current: _taxonomy_url(request, params.kind, current, page=1, created=1),
        page="taxonomy", load=partial(_taxonomy_page, request, catalog, params.kind, query),
        section="create", redirect_303=True,
        repeated=("product_key",),
    )


@router.post("/taxonomy/collections/home-order", name="staff_collection_home_order")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2b, lưu thứ tự trang chủ và giữ trạng thái hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_collection_home_order(
    request: Request, query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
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
    destination = _taxonomy_url(request, "collections", query, **feedback)
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


@router.post("/taxonomy/{kind}/{key}/edit")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3a, lưu thay đổi và kiểm tra loại size khi sửa danh mục (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_edit(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyEditQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    if query.source == "detail":
        current = catalog.get_taxonomy_detail(params.kind, params.key, query)
    else:
        current = query.model_copy(update={_taxonomy_selection_param(params.kind): params.key})
    model = schemas.CategoryEditForm if params.kind == "categories" else schemas.CollectionForm
    return await _submit(
        request, model, partial(catalog.rename_taxonomy, params.kind, params.key),
        lambda _: _taxonomy_url(request, params.kind, current, saved=1),
        page="taxonomy", load=partial(_taxonomy_page, request, catalog, params.kind, current),
        section="edit", item_key=params.key,
    )


@router.post("/taxonomy/{kind}/{key}/delete")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3b, xác nhận xóa mục và tải lại danh sách (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_delete(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    selection = _taxonomy_selection_param(params.kind)
    current = query.model_copy(update={selection: params.key})
    return await _submit(
        request, schemas.ConfirmForm, partial(catalog.delete_taxonomy, params.kind, params.key),
        lambda _: _taxonomy_url(request, params.kind, query, **{selection: None, "page": 1, "deleted": 1}),
        page="taxonomy", load=partial(_taxonomy_page, request, catalog, params.kind, current),
        section="delete", item_key=params.key,
    )


@router.get("/taxonomy/{kind}/{key}")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2c, chuyển URL chi tiết cũ về trang hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_detail(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    current = catalog.get_taxonomy_detail(params.kind, params.key, query)
    destination = _taxonomy_url(request, params.kind, current, page=query.page)
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


@router.get("/taxonomy/{kind}/{key}/candidates")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, tải ứng viên chuyển danh mục hoặc thêm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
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
    save = (
        partial(catalog.remove_taxonomy_products, params.key)
        if remove else partial(catalog.add_taxonomy_products, params.kind, params.key)
    )
    model = schemas.TaxonomyProductsRemoveForm if remove else schemas.TaxonomyProductsForm
    feedback = "removed" if remove else "added"
    selection = _taxonomy_selection_param(params.kind)
    current = query.model_copy(update={selection: params.key})
    required_key = params.key if params.kind == "categories" else None
    return await _submit(
        request, model, save,
        lambda count: _taxonomy_url(request, params.kind, current, **{feedback: count}),
        page="taxonomy", load=partial(_taxonomy_page, request, catalog, params.kind, current, required_key=required_key),
        section="membership", repeated=("product_key",),
        missing_destination=(
            _taxonomy_url(request, params.kind, query, category_key=None, page=1, missing=1) if required_key else None
        ),
    )


@router.post("/taxonomy/{kind}/{key}/products")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, chuyển sản phẩm sang danh mục hoặc thêm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_add(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    return await _submit_membership(request, params, query, catalog, remove=False)


@router.post("/taxonomy/collections/{key}/products/remove")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2e, gỡ sản phẩm đã chọn khỏi bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_remove(
    request: Request, params: Annotated[schemas.CollectionKeyParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], catalog: CatalogServiceDep,
) -> Response:
    item = schemas.TaxonomyItemParams(kind="collections", key=params.key)
    return await _submit_membership(request, item, query, catalog, remove=True)


for route_name in (
    "staff_taxonomy", "staff_taxonomy_create", "staff_taxonomy_edit", "staff_taxonomy_delete",
    "staff_taxonomy_detail", "staff_taxonomy_candidates", "staff_taxonomy_products_add",
    "staff_taxonomy_products_remove",
):
    register_validation_page(route_name, "Không tìm thấy trang", "Không tìm thấy loại phân loại")
