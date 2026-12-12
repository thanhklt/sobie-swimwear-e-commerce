"""Nghiệp vụ UC-28/29/30/31; không phụ thuộc giao diện quản trị."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from typing import Any, Iterable, Literal
import unicodedata
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.promotion import repository, schemas
from app.shared import formatting
from app.shared.money import discounted_price, percent_of

LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_MAX_THRESHOLD_PRICE = 999_999_999_999
_MAX_QUANTITY = 2_147_483_647


class PromotionValidationError(ValueError):
    """A field-specific validation error safe to show beside an input."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


class ProductConflicts(PromotionValidationError):
    def __init__(self, conflicts: dict[str, str]):
        super().__init__("product_id", "Sản phẩm không còn áp dụng được: " + ", ".join(conflicts))
        self.conflicts = conflicts


class PromotionValidationErrors(PromotionValidationError):
    """Nhiều lỗi kiểm tra theo từng trường trên form tạo khuyến mãi."""

    def __init__(self, errors: dict[str, str]):
        first_field, first_message = next(iter(errors.items()))
        super().__init__(first_field, first_message)
        self.errors = dict(errors)


def _as_utc(local_date: date, *, next_day: bool = False) -> datetime:
    """Convert a calendar date in Asia/Ho_Chi_Minh to a UTC timestamptz bound.

    Start date → 00:00:00 that day (inclusive).
    End date → 00:00:00 of the *next* day (exclusive), so the promotion applies
    through the end of the selected calendar day (UC-29/UC-30, BR-004).
    """
    value = local_date + timedelta(days=1) if next_day else local_date
    return datetime.combine(value, time.min, LOCAL_TZ).astimezone(UTC)


def _format_vnd_plain(amount: int) -> str:
    return formatting.vnd_plain(amount)


def _format_percent_vi(value: Decimal) -> str:
    fixed = f"{Decimal(value):.2f}".rstrip("0").rstrip(".")
    return fixed.replace(".", ",") + "%"


def _build_selected_promotion_label(
    selected: dict[str, Any] | None,
    source: str,
    amount: int,
    fallback_code: str,
) -> str:
    if not selected or source == "NONE":
        return "Không có ưu đãi đơn hàng"
    pct_text = _format_percent_vi(Decimal(selected["discount_percentage"]))
    amount_text = _format_vnd_plain(amount)
    threshold = int(selected.get("threshold_price") or 0)
    threshold_clause = f" cho đơn từ {_format_vnd_plain(threshold)}" if threshold > 0 else ""
    if source == "CODE":
        code = selected.get("code") or fallback_code
        return f"Đã áp dụng mã {code}: Giảm {pct_text} (-{amount_text}){threshold_clause}"
    return f"Đang áp dụng ưu đãi đơn hàng: Giảm {pct_text} (-{amount_text}){threshold_clause}"


def _build_product_price_details(
    raw_sizes: Iterable[dict[str, Any]], discount_percentage: Decimal,
) -> dict[str, Any]:
    size_prices = [
        {
            "size": str(item["size"]),
            "original_price": int(item["price"]),
            "discounted_price": discounted_price(int(item["price"]), discount_percentage),
        }
        for item in raw_sizes
        if item.get("price") is not None
    ]
    originals = [item["original_price"] for item in size_prices]
    discounted = [item["discounted_price"] for item in size_prices]
    return {
        "original_min_price": min(originals, default=None),
        "original_max_price": max(originals, default=None),
        "discounted_min_price": min(discounted, default=None),
        "discounted_max_price": max(discounted, default=None),
        "size_prices": size_prices,
    }


def _format_price_range(min_price: int | None, max_price: int | None) -> str:
    if min_price is None:
        return "Chưa có giá bán"
    if max_price is None or min_price == max_price:
        return _format_vnd_plain(min_price)
    return f"{_format_vnd_plain(min_price)} – {_format_vnd_plain(max_price)}"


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


def _voucher_is_eligible_for_home(
    now: datetime, start: datetime | None, end: datetime | None,
    *, enabled: bool, has_uses: bool,
) -> bool:
    return bool(enabled and has_uses and start is not None and end is not None and start <= now < end)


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


async def list_selectable_products(db) -> list[dict[str, Any]]:
    """Lấy danh sách sản phẩm đang bán từ catalog cho form tạo khuyến mãi sản phẩm."""
    return await catalog.active_products_for_promotion(db)


# UC-30 Quản lý voucher — Hiển thị thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def list_promotions(db, promotion_type: str | None = None, now: datetime | None = None):
    now = now or datetime.now(UTC)
    async with transaction(db):
        rows = await repository.list_promotions(db, promotion_type)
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
                start_date=r["promotion_start_date"].astimezone(LOCAL_TZ) if r.get("promotion_start_date") else None,
                end_date=(
                    r["promotion_end_date"].astimezone(LOCAL_TZ) - timedelta(days=1)
                    if r.get("promotion_end_date")
                    else None
                ),
                **price_details,
            ).model_dump()
        )
    return views


# UC-28 Quản lý khuyến mãi theo sản phẩm — Tạo khuyến mãi và xóa cache sau commit (specs/use-cases/promotion/UC-28-manage-product-promotion.md)
async def product_batch(db, form: dict[str, Any], *, save: bool) -> list[dict[str, Any]]:
    """UC-28: kiểm tra toàn bộ lựa chọn trước khi ghi từng chương trình độc lập."""
    ids = [value.strip().upper() for value in form["product_ids"]]
    if form.get("promotion_type") != "PRODUCT" or not ids:
        raise PromotionValidationError("product_id", "Vui lòng chọn sản phẩm.")
    if len(set(ids)) != len(ids):
        raise PromotionValidationError("product_id", "Danh sách có sản phẩm trùng lặp.")
    items = [_normalise_promotion_form({**form, "product_id": pid}) for pid in ids]
    async with transaction(db):
        if save:
            await repository.acquire_promotion_lock(db)
        conflicts = {}
        for item in items:
            try:
                await _validate_promotion_references(db, item)
            except PromotionValidationError as exc:
                conflicts[item["product_id"]] = str(exc)
        if conflicts:
            raise ProductConflicts(conflicts)
        if save:
            for item in items:
                await repository.create_promotion(db, item)
        else:
            prices = await catalog.get_product_variant_prices(db, [item["product_key"] for item in items])
            return [
                {
                    "product_id": item["product_id"],
                    **_build_product_price_details(
                        prices.get(item["product_key"], ()), item["discount_percentage"],
                    ),
                }
                for item in items
            ]
    await catalog.invalidate_product_list()
    return []


# UC-30 Quản lý voucher — Tạo voucher và chọn thứ tự trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def create_promotion(db, form: dict[str, Any]):
    data = _normalise_promotion_form(form)
    kind = data["promotion_type"]
    async with transaction(db):
        await repository.acquire_promotion_lock(db)
        await _validate_promotion_references(db, data)
        created = await repository.create_promotion(db, data)
    if kind == "PRODUCT":
        await catalog.invalidate_product_list()
    elif kind == "CODE":
        await catalog.invalidate_home_vouchers()
    created["status"] = display_status({
        "promotion_status": "ENABLED",
        "promotion_start_date": data["start_date"],
        "promotion_end_date": data["end_date"],
        "promotion_used_amount": 0,
        "promotion_quantity": data["quantity"],
    })
    return created


def _parse_strict_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("not an integer")
    if isinstance(value, int):
        return value
    raw = str(value if value is not None else "").strip()
    if not raw or "_" in raw:
        raise ValueError("invalid integer")
    return int(raw)


def _home_order_no(value: str | None) -> int | None:
    try:
        return schemas.HomeOrderForm(home_order_no=value).home_order_no
    except ValidationError:
        raise PromotionValidationError("home_order_no", "Thứ tự trên trang chủ phải là số nguyên dương hợp lệ.") from None


def _normalise_promotion_form(form: dict[str, Any]) -> dict[str, Any]:
    kind = str(form.get("promotion_type") or "").strip().upper()
    if kind not in {"PRODUCT", "ORDER", "CODE"}:
        raise PromotionValidationError("promotion_type", "Loại khuyến mãi không hợp lệ.")

    errors: dict[str, str] = {}
    data: dict[str, Any] = {"promotion_type": kind}

    raw_discount = str(form.get("discount_percentage", "")).strip()
    try:
        discount = Decimal(raw_discount)
    except (InvalidOperation, TypeError, ValueError):
        errors["discount_percentage"] = "Vui lòng nhập phần trăm giảm hợp lệ."
    else:
        if not discount.is_finite() or not Decimal("0") < discount < Decimal("100"):
            errors["discount_percentage"] = "Phần trăm giảm phải lớn hơn 0 và nhỏ hơn 100."
        else:
            try:
                rounded_discount = discount.quantize(Decimal("0.01"))
            except InvalidOperation:
                errors["discount_percentage"] = "Phần trăm giảm không hợp lệ."
            else:
                if discount != rounded_discount:
                    errors["discount_percentage"] = "Phần trăm giảm chỉ được có tối đa 2 chữ số thập phân."
                else:
                    data["discount_percentage"] = discount

    home_order_no: int | None = None
    try:
        home_order_no = _home_order_no(form.get("home_order_no"))
    except PromotionValidationError as exc:
        errors["home_order_no"] = str(exc)
    else:
        if home_order_no is not None and kind != "CODE":
            errors["home_order_no"] = "Chỉ voucher có thứ tự trên trang chủ."

    start_date_local: date | None = None
    end_date_local: date | None = None

    if kind == "PRODUCT":
        product_id = (form.get("product_id") or "").strip().upper()
        extra_fields = ("threshold_price", "quantity", "start_date", "end_date", "code")
        if any(form.get(field) not in (None, "") for field in extra_fields):
            errors["product_id"] = "Khuyến mãi sản phẩm không có ngưỡng, ngày hiệu lực, mã hoặc giới hạn lượt."
        elif not product_id:
            errors["product_id"] = "Vui lòng chọn sản phẩm."
        elif len(product_id) > 10:
            errors["product_id"] = "Mã sản phẩm không hợp lệ."
        else:
            data.update(product_id=product_id, quantity=None, start_date=None, end_date=None)
    else:
        try:
            threshold = _parse_strict_int(form.get("threshold_price"))
        except (TypeError, ValueError):
            errors["threshold_price"] = "Vui lòng nhập giá trị đơn tối thiểu hợp lệ."
        else:
            if threshold < 0:
                errors["threshold_price"] = "Giá trị đơn tối thiểu phải lớn hơn hoặc bằng 0."
            elif threshold > _MAX_THRESHOLD_PRICE:
                errors["threshold_price"] = "Giá trị đơn tối thiểu vượt quá giới hạn cho phép."
            else:
                data["threshold_price"] = threshold

        try:
            quantity = _parse_strict_int(form.get("quantity"))
        except (TypeError, ValueError):
            errors["quantity"] = "Số lượng được áp dụng phải từ 1 trở lên."
        else:
            if quantity < 1:
                errors["quantity"] = "Số lượng được áp dụng phải từ 1 trở lên."
            elif quantity > _MAX_QUANTITY:
                errors["quantity"] = "Số lượng được áp dụng vượt quá giới hạn cho phép."
            else:
                data["quantity"] = quantity

        try:
            start_date_local = _local_date(form.get("start_date"), "start_date")
        except PromotionValidationError as exc:
            errors["start_date"] = str(exc)
        try:
            end_date_local = _local_date(form.get("end_date"), "end_date")
        except PromotionValidationError as exc:
            errors["end_date"] = str(exc)
        if start_date_local is not None and end_date_local is not None:
            if end_date_local <= start_date_local:
                errors["end_date"] = "Ngày kết thúc phải sau ngày bắt đầu."
            else:
                data.update(
                    start_date=_as_utc(start_date_local),
                    end_date=_as_utc(end_date_local, next_day=True),
                )

        if kind == "CODE":
            code = (form.get("code") or "").strip()
            if not code:
                errors["code"] = "Vui lòng nhập mã voucher."
            elif len(code) > 50:
                errors["code"] = "Mã voucher dài tối đa 50 ký tự."
            else:
                data.update(code=code, home_order_no=home_order_no)

    if errors:
        raise PromotionValidationErrors(errors)

    try:
        schemas.PromotionCreate(
            promotion_type=kind,
            discount_percentage=data["discount_percentage"],
            product_id=data.get("product_id"),
            threshold_price=data.get("threshold_price"),
            quantity=data.get("quantity"),
            code=data.get("code"),
            home_order_no=data.get("home_order_no"),
            start_date=start_date_local,
            end_date=end_date_local,
        )
    except ValidationError as exc:
        field_name = str(exc.errors()[0]["loc"][0]) if exc.errors() and exc.errors()[0].get("loc") else "_form"
        raise PromotionValidationError(field_name, "Dữ liệu khuyến mãi chưa hợp lệ.") from exc

    return data


def _local_date(value: Any, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "").strip())
    except (TypeError, ValueError) as exc:
        label = "Ngày bắt đầu" if field == "start_date" else "Ngày kết thúc"
        raise PromotionValidationError(field, f"{label} chưa hợp lệ.") from exc


async def _validate_promotion_references(db, data: dict[str, Any]) -> None:
    if data["promotion_type"] == "PRODUCT":
        product_key = await catalog.active_product_key(db, data["product_id"])
        if product_key is None:
            raise PromotionValidationError("product_id", "Không tìm thấy sản phẩm đang bán.")
        if await repository.product_has_active_promotion(db, product_key):
            raise PromotionValidationError(
                "product_id", f"Sản phẩm {data['product_id']} đã thuộc một khuyến mãi chưa kết thúc."
            )
        data["product_key"] = product_key
    elif data["promotion_type"] == "CODE" and await repository.code_promotion_exists(db, data["code"]):
        raise PromotionValidationError("code", "Mã voucher đã tồn tại (không phân biệt hoa thường).")


# UC-30 Quản lý voucher — Kiểm tra dữ liệu trước popup xác nhận (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def validate_promotion(db, form: dict[str, Any]) -> dict[str, Any]:
    """Validate fields and database references before showing confirmation."""
    errors: dict[str, str] = {}
    data: dict[str, Any] = {}
    try:
        data = _normalise_promotion_form(form)
    except PromotionValidationErrors as exc:
        errors.update(exc.errors)
        kind = str(form.get("promotion_type") or "").strip().upper()
        data = {"promotion_type": kind}
        if kind == "PRODUCT" and "product_id" not in errors:
            product_id = (form.get("product_id") or "").strip().upper()
            if product_id and len(product_id) <= 10:
                data["product_id"] = product_id
        elif kind == "CODE" and "code" not in errors:
            code = (form.get("code") or "").strip()
            if code and len(code) <= 50:
                data["code"] = code

    needs_db_check = (
        (data.get("promotion_type") == "PRODUCT" and "product_id" in data and "product_id" not in errors)
        or (data.get("promotion_type") == "CODE" and "code" in data and "code" not in errors)
    )
    if needs_db_check:
        async with transaction(db):
            try:
                await _validate_promotion_references(db, data)
                if data.get("promotion_type") == "PRODUCT" and not errors:
                    prices_by_key = (
                        await catalog.get_product_variant_prices(db, [data["product_key"]])
                        if isinstance(data["product_key"], UUID)
                        else {}
                    )
                    details = _build_product_price_details(
                        prices_by_key.get(data["product_key"], ()),
                        data["discount_percentage"],
                    )
                    data["price_summary"] = {
                        "has_prices": details["original_min_price"] is not None,
                        "original_range": _format_price_range(
                            details["original_min_price"], details["original_max_price"],
                        ),
                        "discounted_range": _format_price_range(
                            details["discounted_min_price"], details["discounted_max_price"],
                        ),
                        "sizes": [
                            {
                                "size": item["size"],
                                "original": _format_vnd_plain(item["original_price"]),
                                "discounted": _format_vnd_plain(item["discounted_price"]),
                            }
                            for item in details["size_prices"]
                        ],
                    }
            except PromotionValidationError as exc:
                errors[exc.field] = str(exc)

    if errors:
        raise PromotionValidationErrors(errors)
    return data


def _home_order_version(orders: Iterable[tuple[str, int]]) -> str:
    payload = json.dumps(sorted(orders), separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def voucher_home_order_version(rows: Iterable[dict[str, Any]]) -> str:
    return _home_order_version(
        (row["promotion_id"], row["home_order_no"])
        for row in rows
        if row["promotion_type"] == "CODE" and row["home_order_no"] is not None
    )


# UC-30 Quản lý voucher — Đặt hoặc gỡ thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def set_voucher_home_order(db, promotion_id: str, value: str) -> None:
    home_order_no = _home_order_no(value)
    async with transaction(db):
        await repository.acquire_promotion_lock(db)
        if not await repository.set_voucher_home_order(db, promotion_id.strip().upper(), home_order_no):
            raise PromotionValidationError("home_order_no", "Không tìm thấy voucher.")
    await catalog.invalidate_home_vouchers()


async def reorder_home_vouchers(db, raw_promotion_ids: list[str], expected_version: str) -> None:
    """Cập nhật hàng loạt thứ tự hiển thị voucher trên trang chủ (1..N) và xóa cache."""
    try:
        batch = schemas.HomeVoucherOrderBatch(promotion_ids=raw_promotion_ids)
    except ValidationError as exc:
        msg = exc.errors()[0].get("msg", "Danh sách thứ tự trang chủ không hợp lệ.") if exc.errors() else "Danh sách thứ tự trang chủ không hợp lệ."
        raise PromotionValidationError("home_order_no", msg.replace("Value error, ", "")) from None

    for pid in batch.promotion_ids:
        if len(pid) > 10 or not pid.startswith("KM-") or not pid[3:].isdigit() or len(pid[3:]) != 4:
            raise PromotionValidationError("home_order_no", "Mã voucher cập nhật thứ tự không hợp lệ.")

    async with transaction(db):
        await repository.acquire_promotion_lock(db)
        current_orders = await repository.list_pinned_voucher_orders(db)
        if expected_version != _home_order_version(current_orders):
            raise PromotionValidationError(
                "home_order_version",
                "Thứ tự voucher đã thay đổi. Vui lòng tải lại danh sách trước khi lưu.",
            )
        ok = await repository.replace_voucher_home_orders(db, batch.promotion_ids)
        if not ok:
            raise PromotionValidationError(
                "home_order_no",
                "Chỉ có thể đặt thứ tự hiển thị trang chủ cho các voucher tồn tại trong hệ thống.",
            )
    await catalog.invalidate_home_vouchers()


# UC-09 Xem trang chủ — Chọn voucher được hiển thị (specs/use-cases/catalog/UC-09-view-home-page.md)
async def home_vouchers(db, now: datetime):
    vouchers = []
    boundaries = []
    for code, percent, threshold, start, end, enabled, has_uses in await repository.home_vouchers(db, now):
        boundaries.append(end)
        if start is not None and start > now:
            boundaries.append(start)
        if _voucher_is_eligible_for_home(now, start, end, enabled=enabled, has_uses=has_uses):
            vouchers.append((code, percent, threshold))
    return vouchers, min(boundaries, default=None)


# UC-28 Quản lý khuyến mãi theo sản phẩm — Kết thúc khuyến mãi (specs/use-cases/promotion/UC-28-manage-product-promotion.md)
# UC-30 Quản lý voucher — Ngừng voucher và xóa cache sau commit (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def end_promotion(db, promotion_id: str) -> bool:
    async with transaction(db):
        kind = await repository.end_promotion(db, promotion_id.strip().upper())
    if kind == "PRODUCT":
        await catalog.invalidate_product_list()
    elif kind == "CODE":
        await catalog.invalidate_home_vouchers()
    return bool(kind)


async def product_price(db, product_id: str, sell_price: int) -> tuple[int, str | None]:
    product_key = await catalog.active_product_key(db, product_id)
    if product_key is None:
        return sell_price, None
    promotion = await repository.product_promotion_for_product(db, product_key)
    if promotion is None:
        return sell_price, None
    return discounted_price(sell_price, Decimal(promotion["discount_percentage"])), promotion["promotion_id"]


async def product_promotions_for_products(
    db, product_keys: Iterable[UUID],
) -> dict[UUID, dict[str, Any]]:
    return await repository.product_promotions_for_products(db, product_keys)


async def product_promotion_discount(db, promotion_key) -> Decimal | None:
    """Thông tin dùng để tính đơn giá sau giảm trong snapshot hóa đơn."""
    return await repository.product_promotion_discount(db, promotion_key)


async def quote_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    product_lines: Iterable[tuple[int, int, Decimal]] = (), now: datetime | None = None,
) -> dict[str, Any]:
    """UC-31: subtotal đầu vào đã cộng giá sau khuyến mãi sản phẩm.

    product_lines gồm (giá gốc, số lượng, phần trăm giảm) để trả tổng tiền giảm sản phẩm.
    Gọi từ ordering trong transaction cùng tạo đơn và tăng lượt.
    """
    now = now or datetime.now(UTC)
    product_discount = sum(
        (price - discounted_price(price, pct)) * quantity for price, quantity, pct in product_lines
    )
    # Read-only: caller may already hold a transaction (checkout); do not open a nested one.
    orders = await repository.find_eligible_order_promotions(db, subtotal, now)
    best_order = max(
        orders,
        key=lambda r: percent_of(subtotal, Decimal(r["discount_percentage"])),
        default=None,
    )
    selected = None
    source = "NONE"
    amount = 0
    notice = None
    voucher_error = False
    if best_order:
        amount = percent_of(subtotal, Decimal(best_order["discount_percentage"]))
        selected, source = best_order, "ORDER"
    normalized_voucher = (voucher_code or "").strip()
    if normalized_voucher:
        voucher_error = True
        voucher = await repository.find_code_promotion(db, normalized_voucher)
        if voucher is None or voucher["promotion_status"] == "DISABLED":
            notice = "Voucher không hợp lệ."
        elif now < voucher["promotion_start_date"]:
            notice = "Voucher chưa đến thời gian hiệu lực."
        elif now >= voucher["promotion_end_date"]:
            notice = "Voucher đã hết hạn."
        elif voucher["promotion_used_amount"] >= voucher["promotion_quantity"]:
            notice = "Voucher đã hết lượt sử dụng."
        elif subtotal < int(voucher["threshold_price"]):
            notice = (
                f"Đơn hàng cần đạt tối thiểu {_format_vnd_plain(int(voucher['threshold_price']))} để dùng voucher."
            )
        else:
            voucher_error = False
            voucher_amount = percent_of(subtotal, Decimal(voucher["discount_percentage"]))
            if voucher_amount >= amount:
                selected, source, amount = voucher, "CODE", voucher_amount
            else:
                notice = "Khuyến mãi theo hóa đơn giảm nhiều hơn; voucher không được áp dụng."

    return schemas.DiscountQuote(
        subtotal=subtotal,
        product_discount=int(product_discount),
        selected_discount=int(amount),
        selected_source=source,
        selected_promotion_id=selected["promotion_id"] if selected else None,
        selected_promotion_label=_build_selected_promotion_label(
            selected, source, int(amount), normalized_voucher
        ),
        selected_promotion_key=selected["promotion_key"] if selected else None,
        notice=notice,
        voucher_error=voucher_error,
    ).model_dump(exclude={"requires_reconfirm"})


async def consume_promotion(db, promotion_key) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Gọi trong transaction tạo đơn; UPDATE giới hạn lượt một cách nguyên tử."""
    return await repository.increment_used(db, promotion_key)


async def refund_promotion(db, promotion_key) -> None:
    """Gọi trong transaction hủy đơn (UC-22/UC-24); hoàn cả voucher lẫn ORDER."""
    await repository.decrement_used(db, promotion_key)


def quote_requires_reconfirm(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    """UC-31 E5/AC-10: reconfirm when discount amount *or* source changes."""
    return (
        int(previous.get("selected_discount") or 0) != int(current.get("selected_discount") or 0)
        or (previous.get("selected_source") or "NONE") != (current.get("selected_source") or "NONE")
    )


async def confirm_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    previous_quote: dict[str, Any] | None = None,
    product_lines: Iterable[tuple[int, int, Decimal]] = (),
    now: datetime | None = None,
) -> dict[str, Any]:
    """Re-quote at checkout; if quote changed vs previous display, do not consume.

    Ordering phải gọi hàm này trong cùng transaction với tạo đơn, rồi
    `consume_promotion` khi `requires_reconfirm` là False và có `selected_promotion_key`.
    """
    quote = await quote_order_discount(
        db, subtotal, voucher_code=voucher_code, product_lines=product_lines, now=now,
    )
    if previous_quote is not None and quote_requires_reconfirm(previous_quote, quote):
        quote["requires_reconfirm"] = True
        if quote.get("notice") is None and (
            (previous_quote.get("selected_source") or "NONE") != quote["selected_source"]
        ):
            quote["notice"] = (
                "Nguồn mức giảm đã thay đổi; vui lòng xác nhận lại trước khi đặt hàng."
            )
        return quote
    quote["requires_reconfirm"] = False
    return quote
