"""Phần dùng chung của hai danh sách portal (đơn hàng UC-23, hóa đơn UC-27).

Module riêng của thư mục services (tiền tố `_`): khoảng thời gian, khoảng tiền, phân trang,
nhãn thanh toán. `staff_orders` và `invoices` import trực tiếp các tên cần dùng.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.shared import formatting


STAFF_TIME_PRESETS = (
    ("all", "Tất cả thời gian"),
    ("today", "Hôm nay"),
    ("last_7", "7 ngày gần đây"),
    ("last_30", "30 ngày gần đây"),
    ("last_90", "90 ngày gần đây"),
    ("this_month", "Tháng này"),
    ("last_month", "Tháng trước"),
    ("custom", "Tùy chỉnh"),
)
STAFF_INVOICE_AMOUNT_PRESETS = (
    ("all", "Tất cả giá trị"),
    ("under_500k", "Dưới 500.000đ"),
    ("from_500k", "500.000đ đến dưới 1.000.000đ"),
    ("from_1m", "1.000.000đ đến dưới 2.000.000đ"),
    ("from_2m", "2.000.000đ đến dưới 5.000.000đ"),
    ("from_5m", "Từ 5.000.000đ trở lên"),
    ("custom", "Tùy chỉnh"),
)
_HCM = ZoneInfo("Asia/Ho_Chi_Minh")
_PAYMENT_LABELS = {"COD": "COD", "QR": "QR CODE"}


def _vnd(amount) -> str:
    return formatting.vnd_portal(amount)


def _staff_now() -> datetime:
    return datetime.now(_HCM)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=_HCM)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def _staff_time_bounds(preset: str, date_from: date | None, date_to: date | None, now: datetime):
    today = now.astimezone(_HCM).date()
    if preset == "all":
        return None, None
    if preset == "today":
        return _day_start(today), _day_start(today + timedelta(days=1))
    if preset == "last_7":
        return _day_start(today - timedelta(days=6)), _day_start(today + timedelta(days=1))
    if preset == "last_30":
        return _day_start(today - timedelta(days=29)), _day_start(today + timedelta(days=1))
    if preset == "last_90":
        return _day_start(today - timedelta(days=89)), _day_start(today + timedelta(days=1))
    if preset == "this_month":
        first = today.replace(day=1)
        return _day_start(first), _day_start(_next_month(first))
    if preset == "last_month":
        first_this = today.replace(day=1)
        last_of_prev = first_this - timedelta(days=1)
        return _day_start(last_of_prev.replace(day=1)), _day_start(first_this)
    if preset == "custom":
        if date_from is None or date_to is None:
            raise ValueError("Chọn đủ Từ ngày và Đến ngày.")
        if date_from > today or date_to > today:
            raise ValueError("Không được chọn ngày trong tương lai.")
        if date_from > date_to:
            raise ValueError("Từ ngày không được lớn hơn Đến ngày.")
        return _day_start(date_from), _day_start(date_to + timedelta(days=1))
    raise ValueError("Khoảng thời gian không hợp lệ.")


def _pager_pages(page: int, page_count: int) -> list[int | None]:
    if page_count <= 0:
        return []
    if page_count <= 7:
        return list(range(1, page_count + 1))
    window = {1, page_count, page, page - 1, page + 1, page - 2, page + 2}
    ordered = sorted(p for p in window if 1 <= p <= page_count)
    items: list[int | None] = []
    prev = None
    for num in ordered:
        if prev is not None and num > prev + 1:
            items.append(None)
        items.append(num)
        prev = num
    return items


def _invoice_amount_bounds(preset: str, amount_from: int | None, amount_to: int | None):
    if preset == "all" or not preset:
        return None, None, False
    if preset == "under_500k":
        return None, 500_000, True
    if preset == "from_500k":
        return 500_000, 1_000_000, True
    if preset == "from_1m":
        return 1_000_000, 2_000_000, True
    if preset == "from_2m":
        return 2_000_000, 5_000_000, True
    if preset == "from_5m":
        return 5_000_000, None, False
    if preset == "custom":
        if amount_from is None or amount_to is None:
            raise ValueError("Chọn đủ Giá trị từ và Giá trị đến.")
        if amount_from < 0 or amount_to < 0:
            raise ValueError("Giá trị không được là số âm.")
        if amount_from > amount_to:
            raise ValueError("Giá trị từ không được lớn hơn giá trị đến.")
        return amount_from, amount_to, False
    raise ValueError("Khoảng giá trị không hợp lệ.")


def _payment_label(name: str) -> str:
    return _PAYMENT_LABELS.get(name, name)


def _payment_status_label(status: str) -> str:
    return "Đã thanh toán" if status == "PAID" else "Chưa thanh toán"
