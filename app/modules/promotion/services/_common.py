"""Phần dùng chung của các service promotion: múi giờ, đổi ngày sang UTC, giá sau giảm theo size,
điều kiện voucher lên trang chủ và kiểm tra thứ tự trang chủ.

Module riêng của thư mục services (tiền tố `_`): các service import trực tiếp các tên cần dùng.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.modules.promotion import errors, schemas
from app.shared import formatting
from app.shared.money import discounted_price

_LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _as_utc(local_date: date, *, next_day: bool = False) -> datetime:
    """Convert a calendar date in Asia/Ho_Chi_Minh to a UTC timestamptz bound.

    Start date → 00:00:00 that day (inclusive).
    End date → 00:00:00 of the *next* day (exclusive), so the promotion applies
    through the end of the selected calendar day (UC-29/UC-30, BR-004).
    """
    value = local_date + timedelta(days=1) if next_day else local_date
    return datetime.combine(value, time.min, _LOCAL_TZ).astimezone(UTC)


def _format_vnd_plain(amount: int) -> str:
    return formatting.vnd_plain(amount)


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


def _voucher_is_eligible_for_home(
    now: datetime, start: datetime | None, end: datetime | None,
    *, enabled: bool, has_uses: bool,
) -> bool:
    return bool(enabled and has_uses and start is not None and end is not None and start <= now < end)


def _home_order_no(value: str | None) -> int | None:
    try:
        return schemas.HomeOrderForm(home_order_no=value).home_order_no
    except ValidationError:
        raise errors.PromotionValidationError("home_order_no", "Thứ tự trên trang chủ phải là số nguyên dương hợp lệ.") from None
