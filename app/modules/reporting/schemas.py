"""Dữ liệu dashboard và bảng xếp hạng bán chạy trên trang chủ."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from app.modules.inventory.facade import PurchaseTotal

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


_DATE_ERROR = (
    "Ngày bắt đầu phải nhỏ hơn ngày kết thúc. Nhập ngày theo định dạng dd/mm/yyyy."
)
_SINGLE_DATE_ERROR = "Ngày báo cáo không hợp lệ. Hãy chọn một ngày hoặc một khoảng ngày."
GROUP_BY_OPTIONS = (
    ("product", "Sản phẩm"),
    ("staff", "Nhân viên phụ trách"),
    ("customer", "Khách hàng"),
)
LIMIT_OPTIONS = (
    ("10", "Top 10"),
    ("20", "Top 20"),
    ("all", "Tất cả"),
)
PERIOD_TYPE_OPTIONS = (
    ("quarter", "Theo quý"),
    ("month", "Theo tháng"),
    ("year", "Theo năm"),
)
MONTH_COUNT_OPTIONS = (3, 6, 9, 12)


def _parse_date(value: str) -> date:
    value = value.strip()
    if "/" in value:
        return datetime.strptime(value, "%d/%m/%Y").date()
    return date.fromisoformat(value)


def _parse_period(
    start: str | None, end: str | None, *, allow_single_day: bool = False
) -> ReportPeriod:
    if start is None or end is None:
        raise ValueError(_DATE_ERROR)
    start_date, end_date = _parse_date(start), _parse_date(end)
    if (
        start_date > end_date
        or (start_date == end_date and not allow_single_day)
        or end_date == date.max
    ):
        raise ValueError(_DATE_ERROR)
    period = ReportPeriod(start_date, end_date)
    period.utc_bounds()
    return period


class DashboardQuery(BaseModel):
    from_date: str | None = None
    to_date: str | None = None
    previous_start_date: str | None = None
    previous_end_date: str | None = None
    report_date: str | None = None

    @property
    def error_message(self) -> str:
        return _SINGLE_DATE_ERROR if self.report_date is not None else _DATE_ERROR

    def period(self, current_month: ReportPeriod) -> ReportPeriod:
        if self.from_date is None and self.to_date is None and self.report_date is None:
            return current_month
        if self.report_date is not None:
            if self.from_date is not None or self.to_date is not None:
                raise ValueError(_SINGLE_DATE_ERROR)
            return _parse_period(self.report_date, self.report_date, allow_single_day=True)
        return _parse_period(self.from_date, self.to_date)

    def previous_period(self, current_month: ReportPeriod) -> ReportPeriod:
        try:
            return _parse_period(
                self.previous_start_date, self.previous_end_date, allow_single_day=True
            )
        except (ValueError, OverflowError):
            return current_month


def _parse_year(value: str | None) -> int:
    if value is None or not value.strip():
        raise ValueError("Thiếu năm báo cáo.")
    year = value.strip()
    if len(year) != 4 or not year.isascii() or not year.isdecimal():
        raise ValueError("Năm báo cáo phải có bốn chữ số.")
    parsed = int(year)
    if not (1900 <= parsed <= 9999):
        raise ValueError("Năm báo cáo ngoài phạm vi hỗ trợ.")
    return parsed


class StatisticsFilters(BaseModel):
    year: str | None = None
    group_by: str | None = None
    limit: str | None = None
    period_type: str | None = None
    month_count: str | None = None
    start_month: str | None = None

    def parse(self, *, current_year: int, current_month: int) -> dict:
        selected_period_type = (self.period_type or "quarter").strip().lower()
        if selected_period_type not in dict(PERIOD_TYPE_OPTIONS):
            raise ValueError("Kỳ báo cáo không hợp lệ.")

        selected_group_by = (self.group_by or "product").strip().lower()
        if selected_group_by not in dict(GROUP_BY_OPTIONS):
            raise ValueError("Tiêu chí xem theo không hợp lệ.")

        selected_limit = (self.limit or "10").strip().lower()
        if selected_limit not in dict(LIMIT_OPTIONS):
            raise ValueError("Số dòng hiển thị không hợp lệ.")

        if selected_period_type == "year":
            selected_year = current_year
        elif self.year is None:
            selected_year = current_year
        else:
            selected_year = _parse_year(self.year)

        selected_month_count = 3
        if self.month_count is not None and self.month_count.strip():
            raw_mc = self.month_count.strip()
            if not raw_mc.isascii() or not raw_mc.isdecimal():
                raise ValueError("Số tháng không hợp lệ.")
            selected_month_count = int(raw_mc)
            if selected_month_count not in MONTH_COUNT_OPTIONS:
                raise ValueError("Số tháng chỉ nhận 3, 6, 9 hoặc 12 tháng.")

        max_start_month = 13 - selected_month_count
        if self.start_month is not None and self.start_month.strip():
            raw_sm = self.start_month.strip()
            if not raw_sm.isascii() or not raw_sm.isdecimal():
                raise ValueError("Từ tháng không hợp lệ.")
            selected_start_month = int(raw_sm)
            if not (1 <= selected_start_month <= max_start_month):
                raise ValueError(
                    f"Với {selected_month_count} tháng, Từ tháng phải nằm trong khoảng Tháng 1 đến Tháng {max_start_month}."
                )
        else:
            selected_start_month = max(1, min(current_month - selected_month_count + 1, max_start_month))

        return {
            "year": selected_year,
            "group_by": selected_group_by,
            "limit": selected_limit,
            "period_type": selected_period_type,
            "month_count": selected_month_count,
            "start_month": selected_start_month,
        }


class StatisticsQuery(StatisticsFilters):
    previous_year: str | None = None

    def has_invalid_year(self) -> bool:
        if self.year is None:
            return False
        try:
            _parse_year(self.year)
        except ValueError:
            return True
        return False

    def fallback(self, *, current_year: int, current_month: int) -> dict:
        try:
            year = _parse_year(self.previous_year)
        except ValueError:
            year = current_year
        return StatisticsFilters(year=str(year)).parse(
            current_year=current_year, current_month=current_month
        )
