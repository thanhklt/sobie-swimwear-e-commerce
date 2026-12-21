"""Trang HTML quản lý catalog của nhân viên."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar
from uuid import UUID

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import FormData
from starlette.exceptions import HTTPException

from app.error.exceptions import SessionAccessError
from app.error.handlers import request_validation_error
from app.modules.catalog import schemas
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.services._common import NOTICE
from app.modules.identity.facade import Role
from app.security.session import require_roles
from app.shared.web.rendering import templates

from ._validation import _field_errors

_logger = logging.getLogger(__name__)
_STAFF_HEADERS = {
    "Cache-Control": "no-store",
    "Vary": "HX-Request",
    "Referrer-Policy": "strict-origin",
}
_require_employee = require_roles(Role.EMPLOYEE)
_FormModel = TypeVar("_FormModel", bound=BaseModel)


def _render(
    request: Request, page: str, context: dict[str, Any], status: int = 200,
) -> Response:
    active_nav = request.path_params.get("kind")
    if active_nav not in ("categories", "collections"):
        active_nav = "products"
    return templates.TemplateResponse(
        request,
        f"catalog/{page}.html",
        {"notice": NOTICE, "active_nav": active_nav, **context},
        status_code=status,
        headers=_STAFF_HEADERS,
    )


def _redirect(request: Request, destination: str) -> Response:
    if request.headers.get("HX-Request") == "true":
        return Response(headers={**_STAFF_HEADERS, "HX-Redirect": destination})
    return RedirectResponse(destination, status_code=303, headers=_STAFF_HEADERS)


class _StaffRequest(Request):
    """Giữ lỗi phân tích form để trả đúng trang sau khi kiểm tra quyền, path và query."""

    form_error: HTTPException | None = None

    async def _get_form(self, **limits) -> FormData:
        try:
            return await super()._get_form(**limits)
        except HTTPException as exc:
            if exc.status_code != 400:
                raise
            self.form_error = exc
            return FormData()


class _CatalogStaffRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def staff_response(request: Request) -> Response:
            if request.method == "POST":
                request = _StaffRequest(request.scope, request.receive)
            try:
                return await handler(request)
            except SessionAccessError as exc:
                if exc.status_code == 401:
                    login = request.url_for("portal_login").path
                    if request.method == "GET":
                        return _redirect(request, login)
                    return _render(request, "_common/unauthorized", {"login": login}, 401)
                return _render(request, "_common/error", {
                    "message": "Chức năng chỉ dành cho Nhân viên",
                }, 403)
            except RequestValidationError as exc:
                locations = {tuple(error["loc"][:2]) for error in exc.errors()}
                if ("path", "kind") in locations:
                    return await request_validation_error(request, exc)
                if any(location[0] == "path" for location in locations):
                    return _render(request, "_common/error", {"message": "Khóa không hợp lệ"}, 400)
                errors = _field_errors(exc)
                return _render(request, "_common/error", {"message": "Bộ lọc không hợp lệ", "errors": errors}, 400)

        return staff_response


async def _employee(request: Request) -> None:
    await _require_employee(request)


async def _page(request: Request, page: str, load: Awaitable[dict[str, Any]]) -> Response:
    try:
        return _render(request, page, await load)
    except CatalogError as exc:
        return _render(request, "_common/error", {"message": exc.message}, exc.status)
    except SQLAlchemyError:
        _logger.exception("Catalog database read failed")
        return _render(request, "_common/error", {"message": "Không tải được sản phẩm, vui lòng thử lại"}, 503)


async def _submit(
    submission: schemas.StaffSubmission,
    request: Request,
    model: type[_FormModel],
    save: Callable[[_FormModel], Awaitable[Any]],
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
        if isinstance(request, _StaffRequest) and request.form_error:
            raise request.form_error
        submitted = submission.form_data()
        form = FormData((key, value) for key, value in submitted.multi_items() if isinstance(value, str))
        values = dict(form)
        values.update({key: form.getlist(key) for key in repeated})
        uploads = [(key, value) for key, value in submitted.multi_items() if not isinstance(value, str)]
        if issubclass(model, schemas.CollectionForm):
            if values.get("banner_image") == "":
                values.pop("banner_image")
            if uploads:
                if len(uploads) != 1 or uploads[0][0] != "banner_image":
                    raise CatalogError("Tệp tải lên không hợp lệ")
                if uploads[0][1].filename:
                    values["banner_image"] = uploads[0][1]
        elif model in (schemas.ProductCreate, schemas.GalleryForm):
            if any(key != "gallery_image" for key, _ in uploads) or any(form.getlist("gallery_image")):
                raise CatalogError("Tệp bộ ảnh không hợp lệ.")
            if any(form.getlist("image_url")):
                raise CatalogError("Vui lòng chọn tệp ảnh sản phẩm để tải lên.")
            values["gallery_image"] = [upload for _, upload in uploads if upload.filename]
            if model is schemas.ProductCreate:
                prices = submission.size_prices(form)
                selected = {key.lower() for key in values["size_key"]}
                if prices and not selected and load_sizes is not None:
                    category = schemas.ProductSizeOptionsQuery(category_key=values.get("category_key"))
                    options = await load_sizes(category.category_key)
                    if options["size_type"] == "FREE":
                        selected = {str(key) for key in options["sizes"]}
                values["sell_prices"] = {key: prices[key] for key in selected & prices.keys()}
        elif uploads:
            raise CatalogError("Chỉ nhận trường văn bản.")
        elif model is schemas.VariantBatchSubmission:
            values["sell_prices"] = submission.size_prices(form)
        result = await save(model.model_validate(values))
        target = destination(result) if callable(destination) else destination + "?saved=1"
        if redirect_303:
            return RedirectResponse(target, status_code=303, headers=_STAFF_HEADERS)
        return _redirect(request, target)
    except ValidationError as exc:
        errors = _field_errors(exc)
        if issubclass(model, schemas.TaxonomyNameForm) and "name" in errors:
            name = values.get("name", "")
            errors["name"] = "Tên không được để trống" if not name.strip() else "Tên vượt quá độ dài cho phép"
        if model is schemas.ProductCreate and not values.get("gender_key"):
            errors["gender_key"] = "Vui lòng chọn giới tính"
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
        message = "Dữ liệu biểu mẫu không hợp lệ"
    except CatalogError as exc:
        message, status, errors = exc.message, exc.status, exc.errors
        if issubclass(model, schemas.TaxonomyNameForm) and message in {
            "Tên đã tồn tại", "Tên vượt quá độ dài cho phép",
        }:
            errors["name"], message = message, None
        if model in (schemas.ProductCreate, schemas.ProductUpdate) and message in errors.values():
            message = None
        if model is schemas.VariantBatchSubmission and "Giá bán là bắt buộc" in errors.values():
            message = "Vui lòng nhập giá bán cho các size đã chọn"
    except SQLAlchemyError:
        _logger.exception("Catalog database write failed")
        message, status = "Không thể lưu dữ liệu, vui lòng thử lại.", 503

    failed_context = {"message": message, "errors": errors, "submitted": form.multi_items()}
    try:
        context = await load()
    except CatalogError as exc:
        if missing_destination and exc.status == 404:
            return _redirect(request, missing_destination)
        return _render(request, "_common/error", failed_context, status)
    except SQLAlchemyError:
        return _render(request, "_common/error", failed_context, status)
    if item_key is not None:
        if not any(str(row["key"]) == str(item_key) for row in context["items"]):
            return _render(request, "_common/error", failed_context, status)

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
        except (ValidationError, CatalogError):
            pass
    return _render(request, page, context, status)
