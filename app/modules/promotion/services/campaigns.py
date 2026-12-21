"""Nghiệp vụ quản lý Chiến dịch khuyến mãi (promotion.campaign): danh sách, kiểm tra trước popup,
tạo chiến dịch mới và ngừng chiến dịch trước hạn."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import ValidationError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.promotion import errors as promotion_errors
from app.modules.promotion import schemas
from app.modules.promotion.repository import campaigns as campaign_repository
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services._common import _LOCAL_TZ, _as_utc

_MAX_BUDGET_AMOUNT = 999_999_999_999


def campaign_display_status(row: dict[str, Any], now: datetime | None = None) -> str:
    current = now or datetime.now(UTC)
    if row.get("campaign_status") == "DISABLED":
        return "Đã kết thúc"
    start = row.get("campaign_start_date")
    end = row.get("campaign_end_date")
    if start is not None and current < start:
        return "Sắp diễn ra"
    if end is not None and current >= end:
        return "Đã kết thúc"
    return "Đang hiệu lực"


def _parse_strict_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("not an integer")
    if isinstance(value, int):
        return value
    raw = str(value if value is not None else "").strip()
    if not raw or "_" in raw:
        raise ValueError("invalid integer")
    return int(raw)


def _local_date(value: Any, field: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "").strip())
    except (TypeError, ValueError) as exc:
        label = "Ngày bắt đầu" if field == "start_date" else "Ngày kết thúc"
        raise promotion_errors.PromotionValidationError(field, f"{label} chưa hợp lệ.") from exc


def _normalise_campaign_form(form: dict[str, Any]) -> dict[str, Any]:
    errors: dict[str, str] = {}
    data: dict[str, Any] = {}

    name = str(form.get("campaign_name") or "").strip()
    if not name:
        errors["campaign_name"] = "Vui lòng nhập tên chiến dịch."
    elif len(name) > 255:
        errors["campaign_name"] = "Tên chiến dịch dài tối đa 255 ký tự."
    else:
        data["campaign_name"] = name

    raw_desc = str(form.get("campaign_description") or "").strip()
    if len(raw_desc) > 2000:
        errors["campaign_description"] = "Mô tả chiến dịch dài tối đa 2000 ký tự."
    else:
        data["campaign_description"] = raw_desc or None

    try:
        budget = _parse_strict_int(form.get("budget_amount"))
    except (TypeError, ValueError):
        errors["budget_amount"] = "Hạn mức chiến dịch phải là số nguyên dương (VND)."
    else:
        if budget < 1:
            errors["budget_amount"] = "Hạn mức chiến dịch phải lớn hơn 0."
        elif budget > _MAX_BUDGET_AMOUNT:
            errors["budget_amount"] = "Hạn mức chiến dịch vượt quá giới hạn cho phép."
        else:
            data["budget_amount"] = budget

    start_date_local: date | None = None
    end_date_local: date | None = None
    try:
        start_date_local = _local_date(form.get("start_date"), "start_date")
    except promotion_errors.PromotionValidationError as exc:
        errors["start_date"] = str(exc)
    try:
        end_date_local = _local_date(form.get("end_date"), "end_date")
    except promotion_errors.PromotionValidationError as exc:
        errors["end_date"] = str(exc)

    if start_date_local is not None and end_date_local is not None:
        if end_date_local <= start_date_local:
            errors["end_date"] = "Ngày kết thúc phải sau ngày bắt đầu."
        else:
            data["start_date"] = _as_utc(start_date_local)
            data["end_date"] = _as_utc(end_date_local, next_day=True)

    if errors:
        raise promotion_errors.PromotionValidationErrors(errors)

    try:
        schemas.CampaignCreate(
            campaign_name=data["campaign_name"],
            campaign_description=data["campaign_description"],
            budget_amount=data["budget_amount"],
            start_date=start_date_local,
            end_date=end_date_local,
        )
    except ValidationError as exc:
        field_name = str(exc.errors()[0]["loc"][0]) if exc.errors() and exc.errors()[0].get("loc") else "_form"
        raise promotion_errors.PromotionValidationError(field_name, "Dữ liệu chiến dịch chưa hợp lệ.") from exc

    return data


async def validate_campaign(session_factory, form: dict[str, Any]) -> dict[str, Any]:
    return _normalise_campaign_form(form)


async def create_campaign(session_factory, form: dict[str, Any]) -> dict[str, Any]:
    data = _normalise_campaign_form(form)
    async with session_factory() as db:
        async with transaction(db):
            await promotion_repository.create_a_promotion_lock(db)
            created = await campaign_repository.create_a_campaign(db, data)
    created["status"] = campaign_display_status(created)
    return created


async def list_campaigns(session_factory, now: datetime | None = None) -> list[dict[str, Any]]:
    current = now or datetime.now(UTC)
    async with session_factory() as db:
        if not hasattr(db, "exec"):
            return []
        async with transaction(db):
            rows = await campaign_repository.read_campaigns(db)
    views: list[dict[str, Any]] = []
    for r in rows:
        budget = int(r["campaign_budget_amount"])
        used = int(r["campaign_used_amount"])
        remaining = max(0, budget - used)
        status = campaign_display_status(r, current)
        views.append(
            schemas.CampaignView(
                campaign_id=r["campaign_id"],
                campaign_name=r["campaign_name"],
                campaign_description=r.get("campaign_description"),
                status=status,
                budget_amount=budget,
                used_amount=used,
                remaining_amount=remaining,
                is_exhausted=used >= budget,
                can_add_promotions=status != "Đã kết thúc",
                start_date=r["campaign_start_date"].astimezone(_LOCAL_TZ),
                end_date=r["campaign_end_date"].astimezone(_LOCAL_TZ) - timedelta(days=1),
                promotion_count=int(r.get("promotion_count") or 0),
                product_count=int(r.get("product_count") or 0),
                order_count=int(r.get("order_count") or 0),
                code_count=int(r.get("code_count") or 0),
            ).model_dump()
        )
    return views


async def end_campaign(session_factory, campaign_id: str) -> bool:
    async with session_factory() as db:
        async with transaction(db):
            disabled_types = await campaign_repository.update_a_campaign_to_disabled(db, campaign_id)
    if disabled_types is None:
        return False
    if "PRODUCT" in disabled_types:
        await catalog.invalidate_product_list()
    if "CODE" in disabled_types:
        await catalog.invalidate_home_vouchers()
    return True
