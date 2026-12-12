"""Trang HTML quản lý catalog của nhân viên."""

from functools import partial
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Path, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import register_validation_page
from app.modules.catalog import schemas
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.services import taxonomy as taxonomy_service

from ._portal import _CatalogStaffRoute, _STAFF_HEADERS, _StaffRequest, _employee, _page, _render, _submit

router = APIRouter(
    prefix="/portal/catalog/taxonomy",
    tags=["catalog:staff"],
    dependencies=[Depends(_employee)],
    route_class=_CatalogStaffRoute,
    default_response_class=HTMLResponse,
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
    request: Request, session_factory: SessionFactoryDep, kind: schemas.TaxonomyKind,
    query: schemas.TaxonomyListQuery, *, required_key: UUID | None = None,
) -> dict[str, Any]:
    context = await taxonomy_service.get_taxonomy_page(session_factory, kind, query, required_key=required_key)
    selected = context.get("selected_item", context.get("selected_category"))
    changes = {_taxonomy_selection_param(kind): selected["key"] if selected else None, "page": context.get("page", 1)}
    if kind == "collections":
        changes["collection_page"] = context.get("collection_page", 1)
    current = query.model_copy(update=changes)
    context["selected_item"] = selected
    context["taxonomy_url"] = partial(_taxonomy_url, request, kind, current)
    context["taxonomy_query_string"] = _taxonomy_query_string(kind, current)
    return context


@router.get("/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 2 và luồng 2a/2c, xem hai khung danh mục và bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy(
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    return await _page(request, "portal/taxonomy/taxonomy", _taxonomy_page(request, session_factory, params.kind, query))


@router.post("/{kind}")
# UC-17 Quản lý danh mục và bộ sưu tập — Bước 3–6, tạo danh mục rỗng hoặc tạo bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_create(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.TaxonomyKindParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    model = schemas.CategoryCreateForm if params.kind == "categories" else schemas.CollectionCreateForm

    async def save(body: schemas.TaxonomyNameForm) -> schemas.TaxonomyListQuery:
        key = await taxonomy_service.create_taxonomy(session_factory, params.kind, body)
        if params.kind == "collections":
            return await taxonomy_service.get_created_collection_query(session_factory, key, query)
        return query.model_copy(update={"category_key": key, "page": 1})

    return await _submit(
        submission, request, model, save,
        lambda current: _taxonomy_url(request, params.kind, current, page=1, created=1),
        page="portal/taxonomy/taxonomy", load=partial(_taxonomy_page, request, session_factory, params.kind, query),
        section="create", redirect_303=True,
        repeated=("product_key",) if params.kind == "collections" else (),
    )


@router.post("/collections/home-order", name="staff_collection_home_order")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2b, lưu thứ tự trang chủ và giữ trạng thái hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_collection_home_order(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    feedback = {"saved": "1"}
    try:
        media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if media_type not in {"", "application/x-www-form-urlencoded", "multipart/form-data"}:
            raise CatalogError("Dữ liệu biểu mẫu không hợp lệ")
        if isinstance(request, _StaffRequest) and request.form_error:
            raise request.form_error
        form = submission.form_data()
        body = schemas.CollectionHomeOrderForm.model_validate({"collection_key": form.getlist("collection_key")})
        await taxonomy_service.set_collection_home_order(session_factory, body.collection_key)
    except ValidationError as exc:
        kinds = {error["type"] for error in exc.errors()}
        code = "too_many" if "too_long" in kinds else "duplicate" if "catalog_collection_home_duplicate" in kinds else "invalid"
        feedback = {"home_order_error": code}
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
        feedback = {"home_order_error": "invalid"}
    except CatalogError as exc:
        feedback = {"home_order_error": "not_found" if exc.status == 404 else "invalid"}
    destination = _taxonomy_url(request, "collections", query, **feedback)
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


@router.post("/{kind}/{key}/edit")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3a, lưu thay đổi và kiểm tra loại size khi sửa danh mục (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_edit(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyEditQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    if query.source == "detail":
        current = taxonomy_service.get_taxonomy_detail(params.kind, params.key, query)
    else:
        current = query.model_copy(update={_taxonomy_selection_param(params.kind): params.key})
    model = schemas.CategoryEditForm if params.kind == "categories" else schemas.CollectionForm
    return await _submit(
        submission, request, model, partial(taxonomy_service.rename_taxonomy, session_factory, params.kind, params.key),
        lambda _: _taxonomy_url(request, params.kind, current, saved=1),
        page="portal/taxonomy/taxonomy", load=partial(_taxonomy_page, request, session_factory, params.kind, current),
        section="edit", item_key=params.key,
    )


@router.post("/{kind}/{key}/delete")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 3b, xác nhận xóa mục và tải lại danh sách (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_delete(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    selection = _taxonomy_selection_param(params.kind)
    current = query.model_copy(update={selection: params.key})
    return await _submit(
        submission, request, schemas.ConfirmForm, partial(taxonomy_service.delete_taxonomy, session_factory, params.kind, params.key),
        lambda _: _taxonomy_url(request, params.kind, query, **{selection: None, "page": 1, "deleted": 1}),
        page="portal/taxonomy/taxonomy", load=partial(_taxonomy_page, request, session_factory, params.kind, current),
        section="delete", item_key=params.key,
    )


@router.get("/{kind}/{key}")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2c, chuyển URL chi tiết cũ về trang hai khung (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_detail(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    current = taxonomy_service.get_taxonomy_detail(params.kind, params.key, query)
    destination = _taxonomy_url(request, params.kind, current, page=query.page)
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


@router.get("/{kind}/{key}/candidates")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, tải ứng viên chuyển danh mục hoặc thêm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_candidates(
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyCandidatesQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    try:
        return _render(request, "portal/taxonomy/_taxonomy_candidates", await taxonomy_service.get_taxonomy_candidates(session_factory, params.kind, params.key, query))
    except CatalogError as exc:
        return _render(request, "portal/taxonomy/_taxonomy_candidates", {"message": exc.message}, exc.status)


async def _submit_membership(
    submission: schemas.StaffSubmission,
    request: Request, params: schemas.TaxonomyItemParams, query: schemas.TaxonomyListQuery,
    session_factory: SessionFactoryDep, *, remove: bool,
) -> Response:
    save = (
        partial(taxonomy_service.remove_taxonomy_products, session_factory, params.key)
        if remove else partial(taxonomy_service.add_taxonomy_products, session_factory, params.kind, params.key)
    )
    model = schemas.TaxonomyProductsRemoveForm if remove else schemas.TaxonomyProductsForm
    feedback = "removed" if remove else "added"
    selection = _taxonomy_selection_param(params.kind)
    current = query.model_copy(update={selection: params.key})
    required_key = params.key if params.kind == "categories" else None
    return await _submit(
        submission, request, model, save,
        lambda count: _taxonomy_url(request, params.kind, current, **{feedback: count}),
        page="portal/taxonomy/taxonomy", load=partial(_taxonomy_page, request, session_factory, params.kind, current, required_key=required_key),
        section="membership", repeated=("product_key",),
        missing_destination=(
            _taxonomy_url(request, params.kind, query, category_key=None, page=1, missing=1) if required_key else None
        ),
    )


@router.post("/{kind}/{key}/products")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2d, chuyển sản phẩm sang danh mục hoặc thêm vào bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_add(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.TaxonomyItemParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    return await _submit_membership(submission, request, params, query, session_factory, remove=False)


@router.post("/collections/{key}/products/remove")
# UC-17 Quản lý danh mục và bộ sưu tập — Luồng 2e, gỡ sản phẩm đã chọn khỏi bộ sưu tập (specs/use-cases/catalog/UC-17-manage-taxonomy.md)
async def staff_taxonomy_products_remove(
    submission: Annotated[schemas.StaffSubmission, Form()],
    request: Request, params: Annotated[schemas.CollectionKeyParams, Path()],
    query: Annotated[schemas.TaxonomyListQuery, Query()], session_factory: SessionFactoryDep,
) -> Response:
    item = schemas.TaxonomyItemParams(kind="collections", key=params.key)
    return await _submit_membership(submission, request, item, query, session_factory, remove=True)


for _route_name in (
    "staff_taxonomy", "staff_taxonomy_create", "staff_taxonomy_edit", "staff_taxonomy_delete",
    "staff_taxonomy_detail", "staff_taxonomy_candidates", "staff_taxonomy_products_add",
    "staff_taxonomy_products_remove",
):
    register_validation_page(_route_name, "Không tìm thấy trang", "Không tìm thấy loại phân loại")
