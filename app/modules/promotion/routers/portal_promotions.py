"""Quản trị khuyến mãi trên portal Nhân viên: /portal/promotion/promotions/...

UC-28, UC-29, UC-30: danh sách, tạo, kết thúc, thứ tự voucher trên trang chủ.
"""

from typing import Annotated
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Depends, Form, Path as PathParam, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError

from app.database.dependencies import SessionFactoryDep
from app.modules.promotion import errors, schemas
from app.modules.promotion.routers._portal import (
    _LIST_PATH, _NO_STORE, _append_query_param, _employee_only, _safe_return_url, _same_origin,
)
from app.modules.promotion.services import campaigns as campaign_service
from app.modules.promotion.services import home_vouchers as home_voucher_service
from app.modules.promotion.services import listing, management
from app.shared.web.rendering import templates

router = APIRouter(prefix=_LIST_PATH, tags=["promotion"])


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


def _error_url(message: str, field: str | None = None, kind: str | None = None) -> str:
    url = f"{_LIST_PATH}?error=" + quote(message, safe="")
    if field:
        url += "&field=" + quote(field, safe="")
    if kind:
        url += "&kind=" + quote(kind, safe="")
    return url


def _filter_url(
    kind: str,
    date_from: object,
    date_to: object,
    *,
    campaign: str = "",
    q: str = "",
    status: str = "",
    home: str = "",
    sort: str = "",
) -> str:
    params = {
        key: str(val)
        for key, val in (
            ("campaign", campaign),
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
    return f"{_LIST_PATH}?{urlencode(params)}" if params else _LIST_PATH


@router.get("", response_class=HTMLResponse, name="promotion_admin")
# UC-30 Quản lý voucher — Hiển thị thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_admin(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[schemas.PromotionListQuery, Query()],
    _employee=Depends(_employee_only),
):
    kind = query.kind.strip().upper() if query.kind else ""
    valid_kind = kind if kind in {"PRODUCT", "ORDER", "CODE"} else None
    date_from, date_to, filter_from, filter_to, date_error = listing.parse_filter_dates(
        valid_kind, query.date_from, query.date_to,
    )
    list_filters = listing.normalise_list_filters(
        valid_kind,
        campaign=query.campaign,
        q=query.q,
        status=query.status,
        home=query.home,
        sort=query.sort,
    )
    error = date_error or (query.error or None)
    notice = (query.notice or "").strip() or None

    # The picker also needs active product promotions when opened from the voucher/order tabs.
    fetch_kind = valid_kind if _wants_json(request) or valid_kind == "PRODUCT" else None
    unfiltered_rows = await listing.list_promotions(session_factory, fetch_kind)
    all_rows = [r for r in unfiltered_rows if not valid_kind or r["promotion_type"] == valid_kind]
    products = await listing.list_selectable_products(session_factory)
    product_names = {
        str(p["product_id"]): str(p["product_name"])
        for p in products
        if isinstance(p, dict) and p.get("product_id") and p.get("product_name")
    }
    rows = listing.filter_promotions_by_date(all_rows, filter_from, filter_to)
    rows = listing.filter_and_sort_promotions(
        rows,
        campaign=list_filters["campaign"],
        q=list_filters["q"],
        status=list_filters["status"],
        home=list_filters["home"],
        sort=list_filters["sort"],
        product_names=product_names,
    )
    campaigns = await campaign_service.list_campaigns(session_factory)
    if _wants_json(request):
        payload = {"promotions": jsonable_encoder(rows), "campaigns": jsonable_encoder(campaigns)}
        if valid_kind == "CODE":
            payload["home_order_version"] = home_voucher_service.voucher_home_order_version(all_rows)
        return JSONResponse(
            schemas.PromotionList(**payload).model_dump(mode="json", exclude_unset=True), headers=_NO_STORE,
        )

    has_active_filters = bool(
        valid_kind
        or list_filters["campaign"]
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
    campaign_filter = list_filters["campaign"]
    open_campaigns = [c for c in campaigns if c["can_add_promotions"]]
    selected_campaign = next((c for c in campaigns if c["campaign_id"] == campaign_filter), None)
    product_windows = await listing.list_open_product_promotion_windows(session_factory)
    return templates.TemplateResponse(request, "promotion/portal/promotions/list.html", {
        "campaigns": campaigns,
        "open_campaigns": open_campaigns,
        "campaign_filter": campaign_filter,
        "selected_campaign": selected_campaign,
        "product_windows": product_windows,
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
            campaign=list_filters["campaign"],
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


@router.post("/new", name="promotion_create")
# UC-30 Quản lý voucher — Tạo voucher và chọn thứ tự trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_create(
    session_factory: SessionFactoryDep,
    request: Request,
    body: Annotated[schemas.PromotionForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    form = body.service_form()
    campaign_param = str(form.get("campaign_id") or "").strip().upper()
    campaign_suffix = f"&campaign={quote(campaign_param, safe='')}" if campaign_param.startswith("CD-") else ""
    try:
        if "product_ids" in form:
            await management.product_batch(session_factory, form, save=True)
            notice = quote(f"Đã tạo {len(form['product_ids'])} chương trình khuyến mãi.")
            destination = f"{_LIST_PATH}?kind=PRODUCT{campaign_suffix}&notice={notice}"
            if _wants_json(request):
                return JSONResponse(
                    schemas.PromotionRedirect(redirect=destination).model_dump(mode="json"), headers=_NO_STORE,
                )
            return RedirectResponse(destination, status_code=303, headers=_NO_STORE)
        await management.create_promotion(session_factory, form)
    except errors.PromotionValidationError as exc:
        if _wants_json(request):
            if isinstance(exc, errors.ProductConflicts):
                return JSONResponse(
                    schemas.PromotionConflicts(conflicts=exc.conflicts).model_dump(mode="json"),
                    status_code=409, headers=_NO_STORE,
                )
            return JSONResponse(
                schemas.PromotionFieldErrors(errors={exc.field: str(exc)}).model_dump(mode="json"),
                status_code=422, headers=_NO_STORE,
            )
        return RedirectResponse(
            _error_url(str(exc), exc.field, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except IntegrityError:
        if _wants_json(request):
            return JSONResponse(
                schemas.PromotionFieldErrors(
                    errors={"product_id": "Dữ liệu đã thay đổi. Hãy kiểm tra lại lựa chọn."},
                ).model_dump(mode="json"),
                status_code=409, headers=_NO_STORE,
            )
        return RedirectResponse(
            _error_url("Khuyến mãi bị trùng sản phẩm hoặc mã voucher.", None, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    except (ValueError, KeyError, ArithmeticError) as exc:
        if _wants_json(request):
            return JSONResponse(
                schemas.PromotionFieldErrors(errors={"product_id": "Không thể lưu khuyến mãi."}).model_dump(mode="json"),
                status_code=422, headers=_NO_STORE,
            )
        return RedirectResponse(
            _error_url(str(exc) or "Không thể lưu khuyến mãi.", None, form.get("promotion_type")),
            status_code=303,
            headers=_NO_STORE,
        )
    return RedirectResponse(
        f"{_LIST_PATH}?campaign={quote(campaign_param, safe='')}" if campaign_suffix else _LIST_PATH,
        status_code=303, headers=_NO_STORE,
    )


@router.post("/home-order", name="promotion_home_order_batch")
async def promotion_home_order_batch(
    session_factory: SessionFactoryDep,
    request: Request,
    form: Annotated[schemas.HomeVoucherOrderForm, Form()],
    _employee=Depends(_employee_only),
):
    """Lưu danh sách thứ tự hiển thị của các voucher trên trang chủ."""
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    return_to = _safe_return_url(form.return_to[0]) if form.return_to else f"{_LIST_PATH}?kind=CODE"
    try:
        await home_voucher_service.reorder_home_vouchers(session_factory, form.promotion_id, form.expected_version())
    except errors.PromotionValidationError as exc:
        return RedirectResponse(_append_query_param(return_to, "error", str(exc)), status_code=303, headers=_NO_STORE)
    return RedirectResponse(
        _append_query_param(return_to, "notice", "Đã lưu thứ tự hiển thị voucher trên trang chủ."),
        status_code=303,
        headers=_NO_STORE,
    )


@router.post("/{promotion_id}/home-order", name="promotion_home_order")
# UC-30 Quản lý voucher — Đặt hoặc gỡ thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_home_order(
    session_factory: SessionFactoryDep,
    params: Annotated[schemas.PromotionIdParams, PathParam()],
    request: Request,
    form: Annotated[schemas.VoucherHomeOrderForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    destination = f"{_LIST_PATH}?kind=CODE"
    has_return_to = False
    try:
        if form.return_to:
            has_return_to = True
            destination = _safe_return_url(form.return_to[0])
        await home_voucher_service.set_voucher_home_order(session_factory, params.promotion_id, form.home_order_no_value())
        if has_return_to:
            destination = _append_query_param(destination, "notice", f"Đã cập nhật vị trí trang chủ cho {params.promotion_id.strip().upper()}.")
    except KeyError:
        destination = (
            _append_query_param(destination, "error", "Dữ liệu gửi lên không hợp lệ.")
            if has_return_to
            else _error_url("Dữ liệu gửi lên không hợp lệ.", kind="CODE")
        )
    except errors.PromotionValidationError as exc:
        destination = (
            _append_query_param(destination, "error", str(exc))
            if has_return_to
            else _error_url(str(exc), kind="CODE")
        )
    return RedirectResponse(destination, status_code=303, headers=_NO_STORE)


@router.post("/{promotion_id}/end", name="promotion_end")
async def promotion_end(
    session_factory: SessionFactoryDep,
    params: Annotated[schemas.PromotionIdParams, PathParam()],
    request: Request,
    form: Annotated[schemas.PromotionEndForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    return_to = _safe_return_url(form.return_to_value())
    if not await management.end_promotion(session_factory, params.promotion_id):
        sep = "&" if "?" in return_to else "?"
        return RedirectResponse(
            f"{return_to}{sep}error={quote('Khuyến mãi không tồn tại hoặc đã kết thúc.', safe='')}",
            status_code=303,
            headers=_NO_STORE,
        )
    return RedirectResponse(return_to, status_code=303, headers=_NO_STORE)
