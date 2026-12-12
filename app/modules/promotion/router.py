"""Các endpoint UC-28, UC-29, UC-30 (quản trị khuyến mãi); chỉ gọi promotion.service."""

from typing import Annotated, Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from fastapi import APIRouter, Depends, Path as PathParam, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError

from app.modules.identity.facade import Role
from app.modules.promotion import schemas, service
from app.security.origin import has_allowed_origin
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/admin/promotions", tags=["promotion"])
employee_only = require_roles(Role.EMPLOYEE, login_route="portal_login")
_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_ALLOWED_FILTER_KEYS = ("kind", "q", "status", "home", "sort", "date_from", "date_to")


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


def _error_url(message: str, field: str | None = None, kind: str | None = None) -> str:
    url = "/admin/promotions?error=" + quote(message, safe="")
    if field:
        url += "&field=" + quote(field, safe="")
    if kind:
        url += "&kind=" + quote(kind, safe="")
    return url


def _append_query_param(url: str, key: str, value: str) -> str:
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}{key}={quote(value, safe='')}"


def _filter_url(
    kind: str,
    date_from: object,
    date_to: object,
    *,
    q: str = "",
    status: str = "",
    home: str = "",
    sort: str = "",
) -> str:
    params = {
        key: str(val)
        for key, val in (
            ("kind", kind),
            ("q", q),
            ("status", status),
            ("home", home),
            ("sort", sort),
            ("date_from", date_from),
            ("date_to", date_to),
        )
        if val
    }
    return f"/admin/promotions?{urlencode(params)}" if params else "/admin/promotions"


def _safe_return_url(raw: str | None) -> str:
    """Chỉ giữ đường dẫn nội bộ /admin/promotions và các tham số lọc sạch (bỏ error/field cũ)."""
    target = (raw or "").strip()
    if not target or any(ch in target for ch in ("\r", "\n", "\x00")):
        return "/admin/promotions"
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or parsed.path != "/admin/promotions":
        return "/admin/promotions"
    query_items = parse_qs(parsed.query, keep_blank_values=False)
    clean_params = {
        key: query_items[key][0].strip()
        for key in _ALLOWED_FILTER_KEYS
        if key in query_items and query_items[key][0].strip()
    }
    return f"/admin/promotions?{urlencode(clean_params)}" if clean_params else "/admin/promotions"


def _raw_form(request_body: bytes) -> dict[str, Any]:
    raw = parse_qs(request_body.decode("utf-8"), keep_blank_values=True)
    form: dict[str, Any] = {key: values[0] for key, values in raw.items() if key != "product_ids"}
    if "product_batch" in raw or len(raw.get("product_id", [])) > 1:
        form["product_ids"] = raw.get("product_id", [])
    return form


@router.get("", response_class=HTMLResponse, name="promotion_admin")
# UC-30 Quản lý voucher — Hiển thị thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_admin(
    request: Request,
    query: Annotated[schemas.PromotionListQuery, Query()],
    _employee=Depends(employee_only),
    db=Depends(_db),
):
    kind = query.kind.strip().upper() if query.kind else ""
    valid_kind = kind if kind in {"PRODUCT", "ORDER", "CODE"} else None
    date_from, date_to, filter_from, filter_to, date_error = service.parse_filter_dates(
        valid_kind, query.date_from, query.date_to,
    )
    list_filters = service.normalise_list_filters(
        valid_kind,
        q=query.q,
        status=query.status,
        home=query.home,
        sort=query.sort,
    )
    error = date_error or (query.error or None)
    notice = (query.notice or "").strip() or None

    # The picker also needs active product promotions when opened from the voucher/order tabs.
    fetch_kind = valid_kind if _wants_json(request) or valid_kind == "PRODUCT" else None
    unfiltered_rows = await service.list_promotions(db, fetch_kind)
    all_rows = [r for r in unfiltered_rows if not valid_kind or r["promotion_type"] == valid_kind]
    products = await service.list_selectable_products(db)
    product_names = {
        str(p["product_id"]): str(p["product_name"])
        for p in products
        if isinstance(p, dict) and p.get("product_id") and p.get("product_name")
    }
    rows = service.filter_promotions_by_date(all_rows, filter_from, filter_to)
    rows = service.filter_and_sort_promotions(
        rows,
        q=list_filters["q"],
        status=list_filters["status"],
        home=list_filters["home"],
        sort=list_filters["sort"],
        product_names=product_names,
    )
    if _wants_json(request):
        payload = {"promotions": jsonable_encoder(rows)}
        if valid_kind == "CODE":
            payload["home_order_version"] = service.voucher_home_order_version(all_rows)
        return JSONResponse(payload, headers=_NO_STORE)

    has_active_filters = bool(
        valid_kind
        or date_from
        or date_to
        or list_filters["q"]
        or list_filters["status"]
        or list_filters["home"]
        or list_filters["sort"]
    )
    active_promotions = {
        row["product_id"]: row for row in unfiltered_rows
        if row.get("product_id") and row["status"] == "Đang hiệu lực"
    }
    return templates.TemplateResponse(request, "promotion/promotions.html", {
        "active_promotions": active_promotions,
        "promotions": rows,
        "total_before_subfilters": len(all_rows),
        "kind": valid_kind or "",
        "q": list_filters["q"],
        "status_filter": list_filters["status"],
        "home_filter": list_filters["home"],
        "sort": list_filters["sort"],
        "date_from": date_from or "",
        "date_to": date_to or "",
        "has_active_filters": has_active_filters,
        "current_filter_url": _filter_url(
            valid_kind or "",
            date_from or "",
            date_to or "",
            q=list_filters["q"],
            status=list_filters["status"],
            home=list_filters["home"],
            sort=list_filters["sort"],
        ),
        "error": error,
        "notice": notice,
        "error_field": query.field or "",
        "products": products,
        "active_nav": "promotions",
    }, headers=_NO_STORE)


@router.post("/create", name="promotion_create")
# UC-30 Quản lý voucher — Tạo voucher và chọn thứ tự trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_create(
    request: Request, _employee=Depends(employee_only), db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        form = _raw_form(await request.body())
    except UnicodeDecodeError:
        return RedirectResponse(_error_url("Dữ liệu gửi lên không hợp lệ."), status_code=303, headers=_NO_STORE)
    try:
        if "product_ids" in form:
            await service.product_batch(db, form, save=True)
            notice = quote(f"Đã tạo {len(form['product_ids'])} chương trình khuyến mãi.")
            destination = f"/admin/promotions?kind=PRODUCT&notice={notice}"
            if _wants_json(request):
                return JSONResponse({"redirect": destination}, headers=_NO_STORE)
            return RedirectResponse(destination, status_code=303, headers=_NO_STORE)
        await service.create_promotion(db, form)
    except service.PromotionValidationError as exc:
        if _wants_json(request):
            if isinstance(exc, service.ProductConflicts):
                return JSONResponse({"conflicts": exc.conflicts}, status_code=409, headers=_NO_STORE)
            return JSONResponse({"errors": {exc.field: str(exc)}}, status_code=422, headers=_NO_STORE)
        return RedirectResponse(
            _error_url(str(exc), exc.field, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except IntegrityError:
        if _wants_json(request):
            return JSONResponse({"errors": {"product_id": "Dữ liệu đã thay đổi. Hãy kiểm tra lại lựa chọn."}},
                                status_code=409, headers=_NO_STORE)
        return RedirectResponse(
            _error_url("Khuyến mãi bị trùng sản phẩm hoặc mã voucher.", None, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except (ValueError, KeyError, ArithmeticError) as exc:
        if _wants_json(request):
            return JSONResponse({"errors": {"product_id": "Không thể lưu khuyến mãi."}}, status_code=422, headers=_NO_STORE)
        return RedirectResponse(
            _error_url(str(exc) or "Không thể lưu khuyến mãi.", None, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    return RedirectResponse("/admin/promotions", status_code=303, headers=_NO_STORE)


@router.post("/validate", name="promotion_validate")
# UC-30 Quản lý voucher — Kiểm tra dữ liệu trước popup xác nhận (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_validate(
    request: Request, _employee=Depends(employee_only), db=Depends(_db),
):
    """Preflight form validation so invalid values never reach confirmation."""
    if not _same_origin(request):
        return JSONResponse({"errors": {"_form": "Yêu cầu không hợp lệ."}}, status_code=403, headers=_NO_STORE)
    try:
        form = _raw_form(await request.body())
    except UnicodeDecodeError:
        return JSONResponse({"errors": {"_form": "Dữ liệu gửi lên không hợp lệ."}}, status_code=400, headers=_NO_STORE)
    try:
        if "product_ids" in form:
            previews = await service.product_batch(db, form, save=False)
            return JSONResponse({"valid": True, "products": previews}, headers=_NO_STORE)
        validated = await service.validate_promotion(db, form)
    except service.ProductConflicts as exc:
        return JSONResponse({"conflicts": exc.conflicts}, status_code=409, headers=_NO_STORE)
    except service.PromotionValidationErrors as exc:
        return JSONResponse({"errors": exc.errors}, status_code=422, headers=_NO_STORE)
    except service.PromotionValidationError as exc:
        return JSONResponse({"errors": {exc.field: str(exc)}}, status_code=422, headers=_NO_STORE)
    except (ValueError, KeyError, ArithmeticError) as exc:
        return JSONResponse({"errors": {"_form": str(exc) or "Dữ liệu chưa hợp lệ."}}, status_code=422, headers=_NO_STORE)
    payload: dict[str, object] = {"valid": True}
    if "price_summary" in validated:
        payload["price_summary"] = validated["price_summary"]
    return JSONResponse(payload, headers=_NO_STORE)


@router.post("/home-order", name="promotion_home_order_batch")
async def promotion_home_order_batch(
    request: Request,
    _employee=Depends(employee_only),
    db=Depends(_db),
):
    """Lưu danh sách thứ tự hiển thị của các voucher trên trang chủ."""
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        raw = parse_qs((await request.body()).decode("utf-8"), keep_blank_values=True)
    except UnicodeDecodeError:
        return RedirectResponse(_error_url("Dữ liệu gửi lên không hợp lệ.", kind="CODE"), status_code=303, headers=_NO_STORE)
    return_to = _safe_return_url(raw.get("return_to", [""])[0]) if "return_to" in raw else "/admin/promotions?kind=CODE"
    promotion_ids = raw.get("promotion_id", [])
    expected_version = raw.get("home_order_version", [""])[0]
    try:
        await service.reorder_home_vouchers(db, promotion_ids, expected_version)
    except service.PromotionValidationError as exc:
        return RedirectResponse(_append_query_param(return_to, "error", str(exc)), status_code=303, headers=_NO_STORE)
    return RedirectResponse(
        _append_query_param(return_to, "notice", "Đã lưu thứ tự hiển thị voucher trên trang chủ."),
        status_code=303,
        headers=_NO_STORE,
    )


@router.post("/{promotion_id}/home-order", name="promotion_home_order")
# UC-30 Quản lý voucher — Đặt hoặc gỡ thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_home_order(
    params: Annotated[schemas.PromotionIdParams, PathParam()],
    request: Request,
    _employee=Depends(employee_only),
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    destination = "/admin/promotions?kind=CODE"
    has_return_to = False
    try:
        form = _raw_form(await request.body())
        if "return_to" in form:
            has_return_to = True
            destination = _safe_return_url(form.get("return_to"))
        await service.set_voucher_home_order(db, params.promotion_id, form["home_order_no"])
        if has_return_to:
            destination = _append_query_param(destination, "notice", f"Đã cập nhật vị trí trang chủ cho {params.promotion_id.strip().upper()}.")
    except (UnicodeDecodeError, KeyError):
        destination = (
            _append_query_param(destination, "error", "Dữ liệu gửi lên không hợp lệ.")
            if has_return_to
            else _error_url("Dữ liệu gửi lên không hợp lệ.", kind="CODE")
        )
    except service.PromotionValidationError as exc:
        destination = (
            _append_query_param(destination, "error", str(exc))
            if has_return_to
            else _error_url(str(exc), kind="CODE")
        )
    return RedirectResponse(destination, status_code=303, headers=_NO_STORE)


@router.post("/{promotion_id}/end", name="promotion_end")
async def promotion_end(
    params: Annotated[schemas.PromotionIdParams, PathParam()],
    request: Request,
    _employee=Depends(employee_only),
    db=Depends(_db),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        form = _raw_form(await request.body())
    except UnicodeDecodeError:
        return RedirectResponse(_error_url("Dữ liệu gửi lên không hợp lệ."), status_code=303, headers=_NO_STORE)
    return_to = _safe_return_url(form.get("return_to"))
    if not await service.end_promotion(db, params.promotion_id):
        sep = "&" if "?" in return_to else "?"
        return RedirectResponse(
            f"{return_to}{sep}error={quote('Khuyến mãi không tồn tại hoặc đã kết thúc.', safe='')}",
            status_code=303,
            headers=_NO_STORE,
        )
    return RedirectResponse(return_to, status_code=303, headers=_NO_STORE)
