"""Các endpoint UC-28, UC-29, UC-30, UC-31 (quản trị khuyến mãi); chỉ gọi promotion.service."""

from typing import Annotated
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from fastapi import APIRouter, Depends, Path as PathParam, Query, Request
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
_ALLOWED_FILTER_KEYS = ("kind", "date_from", "date_to")


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)


def _error_url(message: str, field: str | None = None, kind: str | None = None) -> str:
    url = "/admin/promotions?error=" + quote(message, safe="")
    if field:
        url += "&field=" + quote(field, safe="")
    if kind:
        url += "&kind=" + quote(kind, safe="")
    return url


def _filter_url(kind: str, date_from: object, date_to: object) -> str:
    params = {
        key: str(val)
        for key, val in (("kind", kind), ("date_from", date_from), ("date_to", date_to))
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


def _raw_form(request_body: bytes) -> dict[str, str]:
    raw = parse_qs(request_body.decode("utf-8"), keep_blank_values=True)
    return {key: values[0] for key, values in raw.items()}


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
    error = date_error or (query.error or None)
    rows = await service.list_promotions(db, valid_kind)
    rows = service.filter_promotions_by_date(rows, filter_from, filter_to)
    products = await service.list_selectable_products(db)
    return templates.TemplateResponse(request, "promotion/promotions.html", {
        "promotions": rows,
        "kind": valid_kind or "",
        "date_from": date_from or "",
        "date_to": date_to or "",
        "current_filter_url": _filter_url(valid_kind or "", date_from or "", date_to or ""),
        "error": error,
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
        await service.create_promotion(db, form)
    except service.PromotionValidationError as exc:
        return RedirectResponse(
            _error_url(str(exc), exc.field, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except IntegrityError:
        return RedirectResponse(
            _error_url("Khuyến mãi bị trùng sản phẩm hoặc mã voucher.", None, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except (ValueError, KeyError, ArithmeticError) as exc:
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
        validated = await service.validate_promotion(db, form)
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


@router.post("/quote-preview", name="promotion_quote_preview")
async def promotion_quote_preview(
    request: Request, _employee=Depends(employee_only), db=Depends(_db),
):
    """Preview UC-31 for employees without consuming a promotion or creating an order."""
    if not _same_origin(request):
        return JSONResponse({"error": "Yêu cầu không hợp lệ."}, status_code=403, headers=_NO_STORE)
    try:
        form = _raw_form(await request.body())
    except UnicodeDecodeError:
        return JSONResponse({"error": "Dữ liệu gửi lên không hợp lệ."}, status_code=400, headers=_NO_STORE)
    try:
        payload = await service.quote_preview_for_employee(db, form)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=422, headers=_NO_STORE)
    except Exception:
        return JSONResponse(
            {"error": "Không tính được ưu đãi lúc này. Vui lòng thử lại."},
            status_code=500,
            headers=_NO_STORE,
        )
    return JSONResponse(payload, headers=_NO_STORE)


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
    try:
        form = _raw_form(await request.body())
        await service.set_voucher_home_order(db, params.promotion_id, form["home_order_no"])
    except (UnicodeDecodeError, KeyError):
        destination = _error_url("Dữ liệu gửi lên không hợp lệ.", kind="CODE")
    except service.PromotionValidationError as exc:
        destination = _error_url(str(exc), kind="CODE")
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
