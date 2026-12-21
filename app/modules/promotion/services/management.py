"""UC-28, UC-29, UC-30: tạo khuyến mãi thuộc Chiến dịch (kiểm tra trước popup xác nhận,
tạo theo nhóm sản phẩm) và kết thúc khuyến mãi."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.promotion import errors as promotion_errors
from app.modules.promotion import schemas
from app.modules.promotion.repository import campaigns as campaign_repository
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services import listing
from app.modules.promotion.services._common import (
    _build_product_price_details,
    _format_vnd_plain,
    _home_order_no,
)

_MAX_THRESHOLD_PRICE = 999_999_999_999
_MAX_QUANTITY = 2_147_483_647
_CAMPAIGN_ID_RE = re.compile(r"^CD-[0-9]{4}$")


def _format_price_range(min_price: int | None, max_price: int | None) -> str:
    if min_price is None:
        return "Chưa có giá bán"
    if max_price is None or min_price == max_price:
        return _format_vnd_plain(min_price)
    return f"{_format_vnd_plain(min_price)} – {_format_vnd_plain(max_price)}"


async def _resolve_open_campaign(
    db, campaign_id: str, now: datetime | None = None, *, for_update: bool = False,
) -> dict[str, Any]:
    current = now or datetime.now(UTC)
    campaign = await campaign_repository.read_a_campaign_by_id(db, campaign_id, for_update=for_update)
    if campaign is None:
        raise promotion_errors.PromotionValidationError(
            "campaign_id", "Không tìm thấy chiến dịch khuyến mãi.",
        )
    if campaign["campaign_status"] == "DISABLED" or current >= campaign["campaign_end_date"]:
        raise promotion_errors.PromotionValidationError(
            "campaign_id", f"Chiến dịch {campaign['campaign_id']} đã kết thúc, không thể thêm khuyến mãi mới.",
        )
    return campaign


# UC-28 Quản lý khuyến mãi theo sản phẩm — Tạo khuyến mãi và xóa cache sau commit (specs/use-cases/promotion/UC-28-manage-product-promotion.md)
async def product_batch(session_factory, form: dict[str, Any], *, save: bool) -> list[dict[str, Any]]:
    """UC-28: kiểm tra chiến dịch và toàn bộ lựa chọn sản phẩm trước khi ghi từng chương trình độc lập."""
    now = datetime.now(UTC)
    async with session_factory() as db:
        ids = [value.strip().upper() for value in form.get("product_ids", ())]
        if form.get("promotion_type") != "PRODUCT" or not ids:
            raise promotion_errors.PromotionValidationError("product_id", "Vui lòng chọn sản phẩm.")
        if len(set(ids)) != len(ids):
            raise promotion_errors.PromotionValidationError("product_id", "Danh sách có sản phẩm trùng lặp.")
        items = [_normalise_promotion_form({**form, "product_id": pid}) for pid in ids]
        async with transaction(db):
            if save:
                await promotion_repository.create_a_promotion_lock(db)
            campaign = await _resolve_open_campaign(db, items[0]["campaign_id"], now, for_update=save)
            for item in items:
                item.update(
                    campaign_key=campaign["campaign_key"],
                    campaign_id=campaign["campaign_id"],
                    campaign_name=campaign["campaign_name"],
                    start_date=campaign["campaign_start_date"],
                    end_date=campaign["campaign_end_date"],
                )
            conflicts = {}
            for item in items:
                try:
                    await _validate_promotion_references(db, item, now)
                except promotion_errors.PromotionValidationError as exc:
                    conflicts[item["product_id"]] = str(exc)
            if conflicts:
                raise promotion_errors.ProductConflicts(conflicts)
            if save:
                for item in items:
                    await promotion_repository.create_a_promotion(db, item)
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
async def create_promotion(session_factory, form: dict[str, Any]):
    now = datetime.now(UTC)
    async with session_factory() as db:
        data = _normalise_promotion_form(form)
        kind = data["promotion_type"]
        async with transaction(db):
            await promotion_repository.create_a_promotion_lock(db)
            campaign = await _resolve_open_campaign(db, data["campaign_id"], now, for_update=True)
            data.update(
                campaign_key=campaign["campaign_key"],
                campaign_id=campaign["campaign_id"],
                campaign_name=campaign["campaign_name"],
                start_date=campaign["campaign_start_date"],
                end_date=campaign["campaign_end_date"],
            )
            await _validate_promotion_references(db, data, now)
            created = await promotion_repository.create_a_promotion(db, data)
        if kind == "PRODUCT":
            await catalog.invalidate_product_list()
        elif kind == "CODE":
            await catalog.invalidate_home_vouchers()
        created["status"] = listing.display_status(
            {
                "promotion_status": "ENABLED",
                "campaign_status": "ENABLED",
                "promotion_start_date": data["start_date"],
                "promotion_end_date": data["end_date"],
                "promotion_used_amount": 0,
                "promotion_quantity": data.get("quantity"),
            },
            now,
        )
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


def _normalise_promotion_form(form: dict[str, Any]) -> dict[str, Any]:
    kind = str(form.get("promotion_type") or "").strip().upper()
    if kind not in {"PRODUCT", "ORDER", "CODE"}:
        raise promotion_errors.PromotionValidationError("promotion_type", "Loại khuyến mãi không hợp lệ.")

    errors: dict[str, str] = {}
    data: dict[str, Any] = {"promotion_type": kind}

    campaign_id = str(form.get("campaign_id") or "").strip().upper()
    if not campaign_id:
        errors["campaign_id"] = "Vui lòng chọn chiến dịch khuyến mãi."
    elif not _CAMPAIGN_ID_RE.match(campaign_id):
        errors["campaign_id"] = "Mã chiến dịch không hợp lệ."
    else:
        data["campaign_id"] = campaign_id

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
    except promotion_errors.PromotionValidationError as exc:
        errors["home_order_no"] = str(exc)
    else:
        if home_order_no is not None and kind != "CODE":
            errors["home_order_no"] = "Chỉ voucher có thứ tự trên trang chủ."

    if kind == "PRODUCT":
        product_id = (form.get("product_id") or "").strip().upper()
        extra_fields = ("threshold_price", "quantity", "start_date", "end_date", "code")
        if any(form.get(field) not in (None, "") for field in extra_fields):
            errors["product_id"] = "Khuyến mãi sản phẩm không có ngưỡng, ngày hiệu lực riêng, mã hoặc giới hạn lượt."
        elif not product_id:
            errors["product_id"] = "Vui lòng chọn sản phẩm."
        elif len(product_id) > 10:
            errors["product_id"] = "Mã sản phẩm không hợp lệ."
        else:
            data.update(product_id=product_id, quantity=None)
    else:
        if any(form.get(field) not in (None, "") for field in ("start_date", "end_date")):
            errors["campaign_id"] = "Thời gian khuyến mãi được kế thừa trực tiếp từ chiến dịch, không nhập ngày riêng."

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

        if kind == "CODE":
            code = (form.get("code") or "").strip()
            if not code:
                errors["code"] = "Vui lòng nhập mã voucher."
            elif len(code) > 50:
                errors["code"] = "Mã voucher dài tối đa 50 ký tự."
            else:
                data.update(code=code, home_order_no=home_order_no)

    if errors:
        raise promotion_errors.PromotionValidationErrors(errors)

    try:
        schemas.PromotionCreate(
            campaign_id=data["campaign_id"],
            promotion_type=kind,
            discount_percentage=data["discount_percentage"],
            product_id=data.get("product_id"),
            threshold_price=data.get("threshold_price"),
            quantity=data.get("quantity"),
            code=data.get("code"),
            home_order_no=data.get("home_order_no"),
        )
    except ValidationError as exc:
        field_name = str(exc.errors()[0]["loc"][0]) if exc.errors() and exc.errors()[0].get("loc") else "_form"
        raise promotion_errors.PromotionValidationError(field_name, "Dữ liệu khuyến mãi chưa hợp lệ.") from exc

    return data


async def _validate_promotion_references(
    db, data: dict[str, Any], now: datetime | None = None,
) -> None:
    current = now or datetime.now(UTC)
    if data["promotion_type"] == "PRODUCT":
        product_key = await catalog.active_product_key(db, data["product_id"])
        if product_key is None:
            raise promotion_errors.PromotionValidationError("product_id", "Không tìm thấy sản phẩm đang bán.")
        conflict = await promotion_repository.read_a_product_promotion_conflict(
            db,
            product_key,
            data["start_date"],
            data["end_date"],
            current,
        )
        if conflict is not None:
            raise promotion_errors.PromotionValidationError(
                "product_id",
                f"Sản phẩm {data['product_id']} đã thuộc khuyến mãi {conflict['promotion_id']} "
                f"trong chiến dịch {conflict['campaign_id']} có thời gian giao nhau.",
            )
        data["product_key"] = product_key
    elif data["promotion_type"] == "CODE" and await promotion_repository.read_a_code_promotion_exists(db, data["code"]):
        raise promotion_errors.PromotionValidationError("code", "Mã voucher đã tồn tại (không phân biệt hoa thường).")


# UC-30 Quản lý voucher — Kiểm tra dữ liệu trước popup xác nhận (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def validate_promotion(session_factory, form: dict[str, Any]) -> dict[str, Any]:
    """Validate campaign, fields, and database references before showing confirmation."""
    now = datetime.now(UTC)
    async with session_factory() as db:
        errors: dict[str, str] = {}
        data: dict[str, Any] = {}
        try:
            data = _normalise_promotion_form(form)
        except promotion_errors.PromotionValidationErrors as exc:
            errors.update(exc.errors)
            kind = str(form.get("promotion_type") or "").strip().upper()
            data = {"promotion_type": kind}
            campaign_id = str(form.get("campaign_id") or "").strip().upper()
            if campaign_id and _CAMPAIGN_ID_RE.match(campaign_id):
                data["campaign_id"] = campaign_id
            if kind == "PRODUCT" and "product_id" not in errors:
                product_id = (form.get("product_id") or "").strip().upper()
                if product_id and len(product_id) <= 10:
                    data["product_id"] = product_id
            elif kind == "CODE" and "code" not in errors:
                code = (form.get("code") or "").strip()
                if code and len(code) <= 50:
                    data["code"] = code

        has_valid_campaign_format = "campaign_id" in data and "campaign_id" not in errors
        needs_ref_check = (
            (data.get("promotion_type") == "PRODUCT" and "product_id" in data and "product_id" not in errors)
            or (data.get("promotion_type") == "CODE" and "code" in data and "code" not in errors)
        )
        if has_valid_campaign_format or (data.get("promotion_type") == "CODE" and needs_ref_check):
            async with transaction(db):
                campaign: dict[str, Any] | None = None
                if has_valid_campaign_format:
                    try:
                        campaign = await _resolve_open_campaign(db, data["campaign_id"], now)
                        data.update(
                            campaign_key=campaign["campaign_key"],
                            campaign_id=campaign["campaign_id"],
                            campaign_name=campaign["campaign_name"],
                            start_date=campaign["campaign_start_date"],
                            end_date=campaign["campaign_end_date"],
                        )
                    except promotion_errors.PromotionValidationError as exc:
                        errors[exc.field] = str(exc)

                if needs_ref_check and (data.get("promotion_type") == "CODE" or campaign is not None):
                    try:
                        await _validate_promotion_references(db, data, now)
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
                    except promotion_errors.PromotionValidationError as exc:
                        errors[exc.field] = str(exc)

        if errors:
            raise promotion_errors.PromotionValidationErrors(errors)
        return data


# UC-28 Quản lý khuyến mãi theo sản phẩm — Kết thúc khuyến mãi (specs/use-cases/promotion/UC-28-manage-product-promotion.md)
# UC-30 Quản lý voucher — Ngừng voucher và xóa cache sau commit (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def end_promotion(session_factory, promotion_id: str) -> bool:
    async with session_factory() as db:
        async with transaction(db):
            kind = await promotion_repository.update_a_promotion_to_disabled(db, promotion_id.strip().upper())
        if kind == "PRODUCT":
            await catalog.invalidate_product_list()
        elif kind == "CODE":
            await catalog.invalidate_home_vouchers()
        return bool(kind)
