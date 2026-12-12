"""Tầng Route của module reporting: kiểm tra bộ lọc và trả dashboard HTML."""

import math
from datetime import UTC, date, datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from app.error.handlers import LOGIN_ROUTES
from app.modules.identity.facade import Role, SessionPortal
from app.modules.reporting import excel_export, service
from app.modules.reporting.schemas import REPORTING_TIME_ZONE, PeriodStatistics, ReportPeriod
from app.security.session import STAFF_REPORTING_PREFIX, require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix=STAFF_REPORTING_PREFIX)
_HEADERS = {"Cache-Control": "no-store", "Vary": "HX-Request, HX-Target"}
_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_DATE_ERROR = (
    "Ngày bắt đầu phải nhỏ hơn ngày kết thúc. Nhập ngày theo định dạng dd/mm/yyyy."
)
_SINGLE_DATE_ERROR = "Ngày báo cáo không hợp lệ. Hãy chọn một ngày hoặc một khoảng ngày."
QUARTER_RANK_COLORS = ("#3B608C", "#007F7B", "#7657AD", "#A85F2D", "#A23D69")
PIE_COLORS = ("#285783", "#007d76", "#7653ae", "#ad5223", "#a53360", "#647e8b")
_GROUP_BY_OPTIONS = (
    ("product", "Sản phẩm"),
    ("staff", "Nhân viên phụ trách"),
    ("customer", "Khách hàng"),
)
_LIMIT_OPTIONS = (
    ("10", "Top 10"),
    ("20", "Top 20"),
    ("all", "Tất cả"),
)
_PERIOD_TYPE_OPTIONS = (
    ("quarter", "Theo quý"),
    ("month", "Theo tháng"),
    ("year", "Theo năm"),
)
_MONTH_COUNT_OPTIONS = (3, 6, 9, 12)
_GROUP_BY_NOUNS = {
    "product": "sản phẩm",
    "staff": "nhân viên phụ trách",
    "customer": "khách hàng",
}
_SECTION_TITLES = {
    "product": "Doanh thu sản phẩm theo kỳ",
    "staff": "Doanh thu theo nhân viên phụ trách",
    "customer": "Doanh thu theo khách hàng",
}
_EXPORT_GROUP_SLUGS = {
    "product": "san-pham",
    "staff": "nhan-vien",
    "customer": "khach-hang",
}
_EXPORT_LIMIT_SLUGS = {
    "10": "top10",
    "20": "top20",
    "all": "tat-ca",
}


def _statistics_export_filename(period_stats: PeriodStatistics) -> str:
    group_slug = _EXPORT_GROUP_SLUGS[period_stats.group_by]
    limit_slug = _EXPORT_LIMIT_SLUGS[period_stats.limit_value]
    if period_stats.period_type == "month":
        end_month = period_stats.start_month + period_stats.month_count - 1
        period_slug = f"T{period_stats.start_month}-T{end_month}"
    elif period_stats.period_type == "year":
        period_slug = "theo-nam"
    else:
        period_slug = "theo-quy"
    return f"thong-ke-{period_stats.year}-{group_slug}-{period_slug}-{limit_slug}.xlsx"


def _statistics_export_url(request: Request, period_stats: PeriodStatistics) -> str:
    params: dict[str, str | int] = {
        "year": period_stats.year,
        "group_by": period_stats.group_by,
        "limit": period_stats.limit_value,
        "period_type": period_stats.period_type,
    }
    if period_stats.period_type == "month":
        params["month_count"] = period_stats.month_count
        params["start_month"] = period_stats.start_month
    return f"{request.url_for('reporting_statistics_export').path}?{urlencode(params)}"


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


@router.get(
    "/dashboard",
    name="reporting_dashboard",
    response_class=HTMLResponse,
    responses={400: {"description": "Khoảng ngày không hợp lệ"}},
    dependencies=[
        Depends(
            require_roles(Role.EMPLOYEE, login_route=LOGIN_ROUTES[SessionPortal.PORTAL])
        )
    ],
)
async def dashboard(
    request: Request,
    from_date: str | None = None,
    to_date: str | None = None,
    previous_start_date: str | None = None,
    previous_end_date: str | None = None,
    report_date: str | None = None,
) -> HTMLResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    is_page_swap = is_htmx and request.headers.get("HX-Target") == "main-content"
    date_error = None
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_month = ReportPeriod.current_month(today)

    if from_date is None and to_date is None and report_date is None:
        period = current_month
    else:
        try:
            if report_date is not None:
                if from_date is not None or to_date is not None:
                    raise ValueError(_SINGLE_DATE_ERROR)
                period = _parse_period(report_date, report_date, allow_single_day=True)
            else:
                period = _parse_period(from_date, to_date)
        except (ValueError, OverflowError):
            date_error = _SINGLE_DATE_ERROR if report_date is not None else _DATE_ERROR
            if is_htmx and not is_page_swap:
                return templates.TemplateResponse(
                    request,
                    "reporting/reporting/_date_error.html",
                    {"date_error": date_error},
                    status_code=400,
                    headers=_HEADERS
                    | {"HX-Retarget": "#dashboard-errors", "HX-Reswap": "innerHTML"},
                )
            try:
                period = _parse_period(
                    previous_start_date, previous_end_date, allow_single_day=True
                )
            except (ValueError, OverflowError):
                period = current_month

    if is_page_swap:
        template_name = "reporting/reporting/_dashboard_page.html"
    elif is_htmx:
        template_name = "reporting/reporting/_dashboard.html"
    else:
        template_name = "reporting/reporting/dashboard.html"

    return templates.TemplateResponse(
        request,
        template_name,
        {
            "dashboard": await service.get_dashboard(period),
            "period": period,
            "quick_periods": ReportPeriod.quick_choices(today),
            "form_start_date": (from_date or report_date or "")
            if date_error
            else period.start_date.strftime("%d/%m/%Y"),
            "form_end_date": (to_date or report_date or "")
            if date_error
            else period.end_date.strftime("%d/%m/%Y"),
            "date_error": date_error,
            "order_status_labels": service.ORDER_STATUS_LABELS,
            "bestseller_limit": service.DASHBOARD_BESTSELLERS_LIMIT,
            "active_nav": "overview",
            "oob_sidebar": is_page_swap,
            "report_navigation": True,
            "oob_filter": is_htmx and not is_page_swap and not date_error,
        },
        status_code=400 if date_error else 200,
        headers=_HEADERS,
    )


def _format_millions(amount: int) -> str:
    millions = Decimal(abs(amount)) / Decimal("1000000")
    sign = "-" if amount < 0 else ""
    if millions == 0:
        return "0"
    if abs(millions) >= Decimal("100"):
        rounded = millions.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return sign + f"{int(rounded):,}".replace(",", ".")
    step = Decimal("0.1") if abs(millions) >= Decimal("0.1") else Decimal("0.01")
    rounded = millions.quantize(step, rounding=ROUND_HALF_UP)
    if rounded == 0:
        return "0"
    text = f"{rounded:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if "." in text:
        whole, frac = text.split(".", 1)
        return sign + f"{int(whole):,}".replace(",", ".") + "," + frac
    return sign + f"{int(text):,}".replace(",", ".")


def _format_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " ₫"


def _format_amount(amount: int) -> str:
    return f"{amount:,}".replace(",", ".")


_AXIS_NICE_FACTORS = (
    Decimal("1"),
    Decimal("1.5"),
    Decimal("2"),
    Decimal("2.5"),
    Decimal("3"),
    Decimal("4"),
    Decimal("5"),
    Decimal("6"),
    Decimal("7.5"),
    Decimal("8"),
    Decimal("10"),
)


def _nice_axis_max(raw_max: int, *, steps: int = 5) -> int:
    if raw_max <= 0:
        return steps * 1_000_000
    magnitude = 10 ** (len(str(raw_max)) - 1)
    for factor in _AXIS_NICE_FACTORS:
        candidate = int((factor * magnitude).to_integral_value(rounding=ROUND_CEILING))
        if candidate >= raw_max and candidate >= steps:
            return candidate
    return max(steps, 10 * magnitude)


def _bar_height_percent(amount: int, axis_max: int) -> str:
    if amount <= 0 or axis_max <= 0:
        return "0"
    pct = (Decimal(amount) * Decimal("100") / Decimal(axis_max)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP,
    )
    return str(min(Decimal("100"), pct))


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


def _parse_statistics_filters(
    *,
    current_year: int,
    current_month: int,
    year: str | None,
    group_by: str | None,
    limit: str | None,
    period_type: str | None,
    month_count: str | None,
    start_month: str | None,
) -> dict:
    selected_period_type = (period_type or "quarter").strip().lower()
    if selected_period_type not in dict(_PERIOD_TYPE_OPTIONS):
        raise ValueError("Kỳ báo cáo không hợp lệ.")

    selected_group_by = (group_by or "product").strip().lower()
    if selected_group_by not in dict(_GROUP_BY_OPTIONS):
        raise ValueError("Tiêu chí xem theo không hợp lệ.")

    selected_limit = (limit or "10").strip().lower()
    if selected_limit not in dict(_LIMIT_OPTIONS):
        raise ValueError("Số dòng hiển thị không hợp lệ.")

    if selected_period_type == "year":
        selected_year = current_year
    elif year is None:
        selected_year = current_year
    else:
        selected_year = _parse_year(year)

    selected_month_count = 3
    if month_count is not None and month_count.strip():
        raw_mc = month_count.strip()
        if not raw_mc.isascii() or not raw_mc.isdecimal():
            raise ValueError("Số tháng không hợp lệ.")
        selected_month_count = int(raw_mc)
        if selected_month_count not in _MONTH_COUNT_OPTIONS:
            raise ValueError("Số tháng chỉ nhận 3, 6, 9 hoặc 12 tháng.")

    max_start_month = 13 - selected_month_count
    if start_month is not None and start_month.strip():
        raw_sm = start_month.strip()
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


def _build_pie_chart(rows: list, *, grand_total: int, group_by: str) -> dict:
    if grand_total <= 0 or not rows:
        return {"empty": True, "slices": [], "subtitle": ""}

    noun = _GROUP_BY_NOUNS[group_by]
    raw_slices = [(row.name, row.amount) for row in rows[:5]]
    if len(rows) > 5:
        rest_total = grand_total - sum(amount for _, amount in raw_slices)
        if rest_total > 0:
            raw_slices.append((f"{len(rows) - 5} {noun} còn lại", rest_total))

    cx, cy, outer_r, inner_r = 110.0, 110.0, 96.0, 48.0
    angle = -math.pi / 2
    slices = []
    positive_slices = [(name, amount) for name, amount in raw_slices if amount > 0]
    for index, (name, amount) in enumerate(positive_slices):
        share = (Decimal(amount) * Decimal("100") / Decimal(grand_total)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP,
        )
        color = PIE_COLORS[index % len(PIE_COLORS)]
        sweep = (amount / grand_total) * 2 * math.pi
        is_full = len(positive_slices) == 1
        if is_full:
            # SVG arc với điểm đầu trùng điểm cuối sẽ bị ẩn nên tách thành hai nửa vòng tròn.
            path_d = (
                f"M {cx:.2f} {cy - outer_r:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 1 1 {cx:.2f} {cy + outer_r:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 1 1 {cx:.2f} {cy - outer_r:.2f} Z "
                f"M {cx:.2f} {cy - inner_r:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 1 0 {cx:.2f} {cy + inner_r:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 1 0 {cx:.2f} {cy - inner_r:.2f} Z"
            )
            label_x, label_y = cx, cy - (outer_r + inner_r) / 2
        else:
            x1 = cx + outer_r * math.cos(angle)
            y1 = cy + outer_r * math.sin(angle)
            x2 = cx + outer_r * math.cos(angle + sweep)
            y2 = cy + outer_r * math.sin(angle + sweep)
            ix1 = cx + inner_r * math.cos(angle + sweep)
            iy1 = cy + inner_r * math.sin(angle + sweep)
            ix2 = cx + inner_r * math.cos(angle)
            iy2 = cy + inner_r * math.sin(angle)
            large = 1 if sweep > math.pi else 0
            path_d = (
                f"M {x1:.2f} {y1:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 {large} 1 {x2:.2f} {y2:.2f} "
                f"L {ix1:.2f} {iy1:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 {large} 0 {ix2:.2f} {iy2:.2f} Z"
            )
            mid = angle + sweep / 2
            label_r = (outer_r + inner_r) / 2
            label_x = cx + label_r * math.cos(mid)
            label_y = cy + label_r * math.sin(mid)
            angle += sweep

        pct_text = f"{share}%"
        slices.append({
            "name": name,
            "vnd": _format_vnd(amount),
            "pct": pct_text,
            "show_pct_label": share >= Decimal("6.0"),
            "label_x": f"{label_x:.1f}",
            "label_y": f"{label_y:.1f}",
            "color": color,
            "path_d": path_d,
            "tip_title": f"{name}",
            "tip_value": f"{_format_vnd(amount)} ({pct_text})",
        })

    return {
        "empty": False,
        "slices": slices,
        "subtitle": (
            f"Top 5 và {len(rows) - 5} {noun} còn lại" if len(rows) > 5 else f"{len(rows)} {noun}"
        ),
    }


@router.get(
    "/statistics",
    name="reporting_statistics",
    response_class=HTMLResponse,
    responses={400: {"description": "Bộ lọc thống kê không hợp lệ"}},
    dependencies=[
        Depends(
            require_roles(Role.EMPLOYEE, login_route=LOGIN_ROUTES[SessionPortal.PORTAL])
        )
    ],
)
# UC-37 Xem dashboard — Thống kê: AC-12–AC-17 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def statistics(
    request: Request,
    year: str | None = None,
    previous_year: str | None = None,
    group_by: str | None = None,
    limit: str | None = None,
    period_type: str | None = None,
    month_count: str | None = None,
    start_month: str | None = None,
) -> HTMLResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    is_page_swap = is_htmx and request.headers.get("HX-Target") == "main-content"
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_year = today.year
    year_error = None

    try:
        filters = _parse_statistics_filters(
            current_year=current_year,
            current_month=today.month,
            year=year,
            group_by=group_by,
            limit=limit,
            period_type=period_type,
            month_count=month_count,
            start_month=start_month,
        )
    except ValueError as error:
        if year is not None:
            try:
                _parse_year(year)
                year_error = str(error)
            except ValueError:
                year_error = "Năm báo cáo không hợp lệ. Vui lòng chọn năm từ 1900 đến 9999."
        else:
            year_error = str(error)
        if is_htmx and not is_page_swap:
            return templates.TemplateResponse(
                request,
                "reporting/reporting/_date_error.html",
                {"date_error": year_error},
                status_code=400,
                headers=_HEADERS
                | {"HX-Retarget": "#statistics-errors", "HX-Reswap": "innerHTML"},
            )
        try:
            fallback_year = _parse_year(previous_year)
        except ValueError:
            fallback_year = current_year
        filters = _parse_statistics_filters(
            current_year=current_year,
            current_month=today.month,
            year=str(fallback_year),
            group_by=None,
            limit=None,
            period_type=None,
            month_count=None,
            start_month=None,
        )

    period_stats, stats = await service.get_statistics_data(
        filters["year"],
        reference_year=current_year,
        period_type=filters["period_type"],
        group_by=filters["group_by"],
        limit_value=filters["limit"],
        month_count=filters["month_count"],
        start_month=filters["start_month"],
    )
    year_options = sorted(
        {period_stats.year, current_year, *range(max(1900, current_year - 4), current_year + 1)},
        reverse=True,
    )

    largest = max(
        (max(row.revenue, row.expense, abs(row.net_profit)) for row in period_stats.annual_summaries),
        default=0,
    )
    annual_steps = 5
    annual_axis_max = _nice_axis_max(largest, steps=annual_steps)
    step = annual_axis_max // annual_steps
    smallest_profit = min((row.net_profit for row in period_stats.annual_summaries), default=0)
    negative_steps = (max(0, -smallest_profit) + step - 1) // step
    below_zero = negative_steps * step
    annual_axis_span = annual_axis_max + below_zero
    annual_ticks = tuple(_format_millions(tick * step) for tick in range(annual_steps, -negative_steps - 1, -1))
    annual_zero_pct = _bar_height_percent(below_zero, annual_axis_span)
    annual_bars = [
        {
            "year": row.year,
            "series": [
                {
                    "label": label,
                    "color": color,
                    "pct": _bar_height_percent(abs(amount), annual_axis_span),
                    "negative": amount < 0,
                    "vnd": _format_vnd(amount),
                }
                for label, color, amount in (
                    ("Tổng thu", "var(--teal)", row.revenue),
                    ("Tổng chi", "var(--slate-bar)", row.expense),
                    ("Lợi nhuận ròng", "#b5df3b", row.net_profit),
                )
            ],
        }
        for row in period_stats.annual_summaries
    ]

    product_rows = [
        {
            "rank": index,
            "code": row.code,
            "name": row.name,
            "cells": [
                {
                    "text": _format_amount(val),
                    "title": _format_vnd(val),
                }
                for val in row.values
            ],
            "quarters": [
                {
                    "text": _format_amount(val),
                    "title": _format_vnd(val),
                }
                for val in row.values
            ],
            "total_text": _format_amount(row.total),
            "total_title": _format_vnd(row.total),
            "share_text": period_stats.share_text(row.share_percent),
        }
        for index, row in enumerate(period_stats.rows, start=1)
    ]

    largest_period_entry = max(
        (entry.amount for group in period_stats.chart_groups for entry in group.entries),
        default=0,
    )
    period_steps = 5
    quarter_axis_max = _nice_axis_max(largest_period_entry, steps=period_steps)
    quarter_ticks = tuple(
        _format_millions((quarter_axis_max * step) // period_steps)
        for step in range(period_steps, -1, -1)
    )
    quarter_groups = [
        {
            "label": group.label,
            "bars": [
                {
                    "rank": rank,
                    "name": entry.name,
                    "code": entry.code,
                    "pct": _bar_height_percent(entry.amount, quarter_axis_max),
                    "vnd": _format_vnd(entry.amount),
                    "color": QUARTER_RANK_COLORS[rank - 1],
                }
                for rank, entry in enumerate(group.entries[:5], start=1)
            ],
            "empty": not group.entries,
        }
        for group in period_stats.chart_groups
    ]
    pie_chart = (
        _build_pie_chart(
            period_stats.chart_groups[0].entries,
            grand_total=period_stats.grand_total,
            group_by=period_stats.group_by,
        )
        if period_stats.period_type == "year"
        else None
    )

    noun = _GROUP_BY_NOUNS[period_stats.group_by]
    limit_title = (
        f"Top {period_stats.limit_value} {noun}"
        if period_stats.limit_value != "all"
        else f"Tất cả {noun}"
    )
    if period_stats.period_type == "month":
        end_month = period_stats.start_month + period_stats.month_count - 1
        table_title = f"{limit_title} theo tháng (T{period_stats.start_month} – T{end_month}/{period_stats.year})"
        chart_title = f"Top 5 {noun} theo tháng"
        chart_subtitle = "Đơn vị: triệu đồng"
    elif period_stats.period_type == "year":
        table_title = f"{limit_title} năm {period_stats.year}"
        chart_title = f"Tỷ trọng doanh thu năm {period_stats.year}"
        chart_subtitle = pie_chart["subtitle"]
    else:
        table_title = f"{limit_title} theo doanh thu"
        chart_title = f"Top 5 {noun} theo quý"
        chart_subtitle = "Xếp theo doanh thu trong từng quý · Đơn vị: triệu đồng"

    start_month_options = list(range(1, 14 - period_stats.month_count))
    section_title = _SECTION_TITLES[period_stats.group_by]

    if is_page_swap:
        template_name = "reporting/reporting/_statistics_page.html"
    elif is_htmx:
        template_name = "reporting/reporting/_statistics.html"
    else:
        template_name = "reporting/reporting/statistics.html"

    return templates.TemplateResponse(
        request,
        template_name,
        {
            "stats": stats,
            "period_stats": period_stats,
            "current_year": current_year,
            "export_url": _statistics_export_url(request, period_stats),
            "export_filename": _statistics_export_filename(period_stats),
            "oob_statistics_export": is_htmx and request.headers.get("HX-Target") == "statistics-results",
            "year_options": year_options,
            "group_by_options": _GROUP_BY_OPTIONS,
            "limit_options": _LIMIT_OPTIONS,
            "period_type_options": _PERIOD_TYPE_OPTIONS,
            "month_count_options": _MONTH_COUNT_OPTIONS,
            "start_month_options": start_month_options,
            "group_by_label": dict(_GROUP_BY_OPTIONS)[period_stats.group_by],
            "section_title": section_title,
            "table_title": table_title,
            "chart_title": chart_title,
            "chart_subtitle": chart_subtitle,
            "year_error": year_error,
            "annual_ticks": annual_ticks,
            "annual_zero_pct": annual_zero_pct,
            "annual_bars": annual_bars,
            "product_rows": product_rows,
            "quarter_ticks": quarter_ticks,
            "quarter_groups": quarter_groups,
            "pie_chart": pie_chart,
            "format_millions": _format_millions,
            "format_vnd": _format_vnd,
            "format_amount": _format_amount,
            "active_nav": "statistics",
            "oob_sidebar": is_page_swap,
            "report_navigation": True,
        },
        status_code=400 if year_error else 200,
        headers=_HEADERS,
    )


@router.get(
    "/statistics/export",
    name="reporting_statistics_export",
    response_class=Response,
    dependencies=[
        Depends(
            require_roles(Role.EMPLOYEE, login_route=LOGIN_ROUTES[SessionPortal.PORTAL])
        )
    ],
)
# UC-37 Xem dashboard — Thống kê: xuất Excel AC-16 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def statistics_export(
    year: str | None = None,
    group_by: str | None = None,
    limit: str | None = None,
    period_type: str | None = None,
    month_count: str | None = None,
    start_month: str | None = None,
) -> Response:
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_year = today.year
    try:
        filters = _parse_statistics_filters(
            current_year=current_year,
            current_month=today.month,
            year=year,
            group_by=group_by,
            limit=limit,
            period_type=period_type,
            month_count=month_count,
            start_month=start_month,
        )
    except ValueError as error:
        return PlainTextResponse(str(error), status_code=400, headers=_HEADERS)

    period_stats, _ = await service.get_statistics_data(
        filters["year"],
        reference_year=current_year,
        period_type=filters["period_type"],
        group_by=filters["group_by"],
        limit_value=filters["limit"],
        month_count=filters["month_count"],
        start_month=filters["start_month"],
    )
    try:
        payload = excel_export.build_statistics_xlsx(period_stats, datetime.now(UTC))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return PlainTextResponse("Không xuất được file Excel.", status_code=500, headers=_HEADERS)

    filename = _statistics_export_filename(period_stats)
    return Response(
        content=payload,
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            **_HEADERS,
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
