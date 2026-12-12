"""Dữ liệu dashboard và bảng xếp hạng bán chạy trên trang chủ."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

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

    @classmethod
    def year_bounds(cls, year: int) -> tuple[datetime, datetime]:
        return cls(date(year, 1, 1), date(year, 12, 31)).utc_bounds()

    @classmethod
    def quarter_bounds(cls, year: int) -> tuple[tuple[datetime, datetime], ...]:
        quarters = (
            (date(year, 1, 1), date(year, 3, 31)),
            (date(year, 4, 1), date(year, 6, 30)),
            (date(year, 7, 1), date(year, 9, 30)),
            (date(year, 10, 1), date(year, 12, 31)),
        )
        return tuple(cls(start, end).utc_bounds() for start, end in quarters)

    @classmethod
    def month_bounds(
        cls, year: int, start_month: int, month_count: int,
    ) -> tuple[tuple[int, datetime, datetime], ...]:
        bounds = []
        for offset in range(month_count):
            month = start_month + offset
            final_day = monthrange(year, month)[1]
            starts_at, ends_before = cls(
                date(year, month, 1), date(year, month, final_day),
            ).utc_bounds()
            bounds.append((month, starts_at, ends_before))
        return tuple(bounds)

    def utc_bounds(self) -> tuple[datetime, datetime]:
        start = datetime.combine(self.start_date, time.min, REPORTING_TIME_ZONE)
        if self.end_date == date.max:
            # Nửa đêm hôm sau vượt date.max theo giờ Việt Nam, nhưng vẫn biểu diễn được ở UTC.
            final_instant = datetime.combine(self.end_date, time.max, REPORTING_TIME_ZONE)
            end_utc = final_instant.astimezone(UTC) + timedelta(microseconds=1)
        else:
            end = datetime.combine(
                self.end_date + timedelta(days=1), time.min, REPORTING_TIME_ZONE
            )
            end_utc = end.astimezone(UTC)
        return start.astimezone(UTC), end_utc


@dataclass(frozen=True, slots=True)
class TopProduct:
    code: str
    name: str
    quantity: int
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class Dashboard:
    revenue: int
    gross_profit: int
    orders_by_status: dict[str, int]
    top_products: list[TopProduct]
    purchase_totals: list[PurchaseTotal]


@dataclass(frozen=True, slots=True)
class AnnualFinancialSummary:
    year: int
    revenue: int
    expense: int
    net_profit: int


@dataclass(frozen=True, slots=True)
class QuarterlyTopProduct:
    code: str
    name: str
    quarters: tuple[int, int, int, int]
    total: int
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class QuarterTopEntry:
    code: str
    name: str
    amount: int


@dataclass(frozen=True, slots=True)
class QuarterlyStatistics:
    year: int
    annual_summaries: list[AnnualFinancialSummary]
    top_products: list[QuarterlyTopProduct]
    quarter_top_products: tuple[list[QuarterTopEntry], ...]
    quarter_totals: tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class PeriodColumn:
    key: str
    label: str


@dataclass(frozen=True, slots=True)
class PeriodRevenueRow:
    code: str
    name: str
    values: tuple[int, ...]
    total: int
    share_percent: Decimal


@dataclass(frozen=True, slots=True)
class PeriodChartGroup:
    label: str
    entries: list[QuarterTopEntry]


@dataclass(frozen=True, slots=True)
class PeriodStatistics:
    year: int
    period_type: str
    group_by: str
    limit_value: str
    month_count: int
    start_month: int
    annual_summaries: list[AnnualFinancialSummary]
    columns: tuple[PeriodColumn, ...]
    rows: list[PeriodRevenueRow]
    column_totals: tuple[int, ...]
    grand_total: int
    chart_groups: tuple[PeriodChartGroup, ...]
    total_matching_count: int
    visible_total: int | None = None
    visible_share: Decimal | None = None

    def share_text(self, percent: Decimal | None) -> str:
        return f"{percent}%" if self.grand_total and percent is not None else "—"

    @property
    def total_share_text(self) -> str:
        return "100.0%" if self.grand_total else "—"


# UC-09 — Một dòng trong bảng xếp hạng bán chạy cache ở Redis.
class TopSeller(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = Field(pattern=r"^SP-[0-9]{4}$")
    quantity: int = Field(gt=0, strict=True)
