"""UC-28, UC-29, UC-30: danh sách khuyến mãi trên portal Nhân viên, lọc theo ngày, từ khóa,
trạng thái, vị trí trang chủ và sắp xếp."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Iterable
import unicodedata

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.promotion import schemas
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services._common import (
    _LOCAL_TZ,
    _build_product_price_details,
    _voucher_is_eligible_for_home,
)


def display_status(row: dict[str, Any], now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    if row["promotion_status"] == "DISABLED":
        return "Đã kết thúc"
    start, end = row.get("promotion_start_date"), row.get("promotion_end_date")
    if start is None:
        return "Đang hiệu lực"
    if now < start:
        return "Sắp diễn ra"
    if now >= end:
        return "Đã kết thúc"
    return "Đang hiệu lực"


def parse_filter_dates(
    kind: str | None, raw_from: str | None, raw_to: str | None,
) -> tuple[date | None, date | None, date | None, date | None, str | None]:
    """Chuẩn hóa bộ lọc ngày theo UC-28 1b, UC-29 1c và UC-30 1c."""
    error: str | None = None
    try:
        date_from = date.fromisoformat(raw_from.strip()) if raw_from and raw_from.strip() else None
        date_to = date.fromisoformat(raw_to.strip()) if raw_to and raw_to.strip() else None
    except ValueError:
        return None, None, None, None, "Ngày lọc không hợp lệ."

    if kind == "PRODUCT":
        return None, None, None, None, None

    filter_from, filter_to = date_from, date_to
    if date_from and date_to and date_from > date_to:
        error = "Ngày bắt đầu lọc phải trước hoặc bằng ngày kết thúc."
        filter_from = filter_to = None
    return date_from, date_to, filter_from, filter_to, error


def filter_promotions_by_date(
    rows: Iterable[dict[str, Any]], date_from: date | None, date_to: date | None,
) -> list[dict[str, Any]]:
    """UC-29 1c / UC-30 1c: giữ các chương trình có khoảng hiệu lực giao với [date_from, date_to]."""
    items = list(rows)
    if date_from is None and date_to is None:
        return items
    return [
        r for r in items
        if r["promotion_type"] != "PRODUCT"
        and (date_to is None or r["start_date"] is None or r["start_date"].date() <= date_to)
        and (date_from is None or r["end_date"] is None or r["end_date"].date() >= date_from)
    ]


_STATUS_FILTER_MAP: dict[str, str] = {
    "ACTIVE": "Đang hiệu lực",
    "UPCOMING": "Sắp diễn ra",
    "ENDED": "Đã kết thúc",
}


_VALID_HOME_FILTERS = frozenset({"SHOWN", "HIDDEN"})


_VALID_SORTS = frozenset({"id_desc", "id_asc", "discount_desc", "discount_asc", "home_asc"})


def _fold_search_text(text: str) -> str:
    lowered = text.lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", lowered)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _promo_id_number(promotion_id: str) -> int:
    raw = str(promotion_id or "")
    digits = raw[3:] if raw.startswith("KM-") else raw
    return int(digits) if digits.isdigit() else 0


def normalise_list_filters(
    kind: str | None,
    *,
    q: str | None = None,
    status: str | None = None,
    home: str | None = None,
    sort: str | None = None,
) -> dict[str, str]:
    clean_q = (q or "").strip()
    clean_status = (status or "").strip().upper()
    if clean_status not in (*_STATUS_FILTER_MAP.keys(), "EXHAUSTED"):
        clean_status = ""
    if kind == "PRODUCT" and clean_status in {"UPCOMING", "EXHAUSTED"}:
        clean_status = ""

    clean_home = (home or "").strip().upper()
    if clean_home not in _VALID_HOME_FILTERS or kind in {"PRODUCT", "ORDER"}:
        clean_home = ""

    clean_sort = (sort or "").strip().lower()
    if clean_sort not in _VALID_SORTS:
        clean_sort = ""
    if kind in {"PRODUCT", "ORDER"} and clean_sort == "home_asc":
        clean_sort = ""

    return {
        "q": clean_q,
        "status": clean_status,
        "home": clean_home,
        "sort": clean_sort,
    }


def filter_and_sort_promotions(
    rows: Iterable[dict[str, Any]],
    *,
    q: str = "",
    status: str = "",
    home: str = "",
    sort: str = "",
    product_names: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Lọc danh sách khuyến mãi theo từ khóa, trạng thái, vị trí trang chủ và sắp xếp."""
    items = list(rows)
    needle_raw = q.strip().lower()
    needle_folded = _fold_search_text(needle_raw) if needle_raw else ""

    if needle_raw:
        matched: list[dict[str, Any]] = []
        for row in items:
            pid = str(row.get("promotion_id") or "")
            code = str(row.get("code") or "")
            prod_id = str(row.get("product_id") or "")
            prod_name = str(
                row.get("product_name")
                or (product_names.get(prod_id) if product_names and prod_id else "")
                or ""
            )
            hay_raw = f"{pid} {code} {prod_id} {prod_name}".lower()
            if needle_raw in hay_raw or (needle_folded and needle_folded in _fold_search_text(hay_raw)):
                matched.append(row)
        items = matched

    if status in _STATUS_FILTER_MAP:
        expected_label = _STATUS_FILTER_MAP[status]
        items = [r for r in items if r.get("status") == expected_label]
    elif status == "EXHAUSTED":
        items = [
            r for r in items
            if r.get("is_exhausted")
            or (
                r.get("quantity") is not None
                and int(r.get("used_amount") or 0) >= int(r["quantity"])
            )
        ]

    if home in _VALID_HOME_FILTERS:
        show_visible = home == "SHOWN"
        items = [
            row for row in items
            if row["promotion_type"] == "CODE"
            and (row["home_order_no"] is not None and row["is_home_eligible"]) == show_visible
        ]

    if sort == "id_desc":
        items.sort(key=lambda r: _promo_id_number(r.get("promotion_id", "")), reverse=True)
    elif sort == "id_asc":
        items.sort(key=lambda r: _promo_id_number(r.get("promotion_id", "")))
    elif sort == "discount_desc":
        items.sort(
            key=lambda r: (
                -Decimal(str(r.get("discount_percentage") or 0)),
                _promo_id_number(r.get("promotion_id", "")),
            )
        )
    elif sort == "discount_asc":
        items.sort(
            key=lambda r: (
                Decimal(str(r.get("discount_percentage") or 0)),
                _promo_id_number(r.get("promotion_id", "")),
            )
        )
    elif sort == "home_asc":
        items.sort(
            key=lambda r: (
                0 if r.get("home_order_no") is not None else 1,
                int(r["home_order_no"]) if r.get("home_order_no") is not None else 0,
                _promo_id_number(r.get("promotion_id", "")),
            )
        )

    return items


async def list_selectable_products(session_factory) -> list[dict[str, Any]]:
    """Lấy danh sách sản phẩm đang bán từ catalog cho form tạo khuyến mãi sản phẩm."""
    async with session_factory() as db:
        return await catalog.active_products_for_promotion(db)


# UC-30 Quản lý voucher — Hiển thị thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def list_promotions(session_factory, promotion_type: str | None = None, now: datetime | None = None):
    async with session_factory() as db:
        now = now or datetime.now(UTC)
        async with transaction(db):
            rows = await promotion_repository.read_promotions(db, promotion_type)
            product_keys = [r["product_key"] for r in rows if r.get("product_key")]
            products_by_key = await catalog.get_products_by_keys(db, product_keys) if product_keys else {}
            prices_by_key = await catalog.get_product_variant_prices(db, product_keys) if product_keys else {}
        views = []
        for r in rows:
            quantity = r.get("promotion_quantity")
            used_amount = r["promotion_used_amount"]
            pct = Decimal(r["discount_percentage"])
            price_details = (
                _build_product_price_details(prices_by_key.get(r.get("product_key"), ()), pct)
                if r["promotion_type"] == "PRODUCT"
                else {}
            )
            views.append(
                schemas.PromotionView(
                    promotion_id=r["promotion_id"],
                    promotion_type=r["promotion_type"],
                    status=display_status(r, now),
                    discount_percentage=pct,
                    product_id=products_by_key[r["product_key"]].product_id if r.get("product_key") in products_by_key else None,
                    product_name=products_by_key[r["product_key"]].product_name if r.get("product_key") in products_by_key else None,
                    code=r.get("code"),
                    threshold_price=int(r["threshold_price"]) if r.get("threshold_price") is not None else None,
                    quantity=quantity,
                    home_order_no=r.get("promotion_home_order_no"),
                    used_amount=used_amount,
                    is_exhausted=quantity is not None and used_amount >= quantity,
                    is_home_eligible=r["promotion_type"] == "CODE" and _voucher_is_eligible_for_home(
                        now, r.get("promotion_start_date"), r.get("promotion_end_date"),
                        enabled=r["promotion_status"] == "ENABLED",
                        has_uses=quantity is not None and used_amount < quantity,
                    ),
                    start_date=r["promotion_start_date"].astimezone(_LOCAL_TZ) if r.get("promotion_start_date") else None,
                    end_date=(
                        r["promotion_end_date"].astimezone(_LOCAL_TZ) - timedelta(days=1)
                        if r.get("promotion_end_date")
                        else None
                    ),
                    **price_details,
                ).model_dump()
            )
        return views
