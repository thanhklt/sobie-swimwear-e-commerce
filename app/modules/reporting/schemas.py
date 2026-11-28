"""Dữ liệu dashboard và bảng xếp hạng bán chạy trên trang chủ."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.modules.inventory.schemas import PurchaseTotal

REPORTING_TIME_ZONE = ZoneInfo("Asia/Ho_Chi_Minh")


@dataclass(frozen=True, slots=True)
class ReportPeriod:
    start_date: date
    end_date: date

    @classmethod
    def current_month(cls, today: date | None = None) -> "ReportPeriod":
        today = today or datetime.now(REPORTING_TIME_ZONE).date()
        final_day = monthrange(today.year, today.month)[1]
        return cls(today.replace(day=1), today.replace(day=final_day))

    @classmethod
    def quick_choices(cls, today: date) -> tuple[tuple[str, "ReportPeriod"], ...]:
        yesterday = today - timedelta(days=1)
        previous_month_end = today.replace(day=1) - timedelta(days=1)
        quarter_start_month = ((today.month - 1) // 3) * 3 + 1
        previous_quarter_end = today.replace(month=quarter_start_month, day=1) - timedelta(days=1)
        previous_quarter_start = previous_quarter_end.replace(
            month=previous_quarter_end.month - 2, day=1
        )
        return (
            ("Hôm nay", cls(today, today)),
            ("Hôm qua", cls(yesterday, yesterday)),
            ("7 ngày trước", cls(today - timedelta(days=7), yesterday)),
            ("Tháng trước", cls(previous_month_end.replace(day=1), previous_month_end)),
            ("Quý trước", cls(previous_quarter_start, previous_quarter_end)),
        )

    def utc_bounds(self) -> tuple[datetime, datetime]:
        start = datetime.combine(self.start_date, time.min, REPORTING_TIME_ZONE)
        end = datetime.combine(
            self.end_date + timedelta(days=1), time.min, REPORTING_TIME_ZONE
        )
        return start.astimezone(UTC), end.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class TopProduct:
    code: str
    name: str
    quantity: int
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class LowStock:
    sku: str
    product_name: str
    quantity: int
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class Dashboard:
    revenue: int
    gross_profit: int
    orders_by_status: dict[str, int]
    top_products: list[TopProduct]
    low_stock: list[LowStock]
    purchase_totals: list[PurchaseTotal]


@dataclass(frozen=True, slots=True)
class HomeBestseller:
    product_id: str
    quantity: int
