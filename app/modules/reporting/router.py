"""Tầng Route của module reporting: kiểm tra bộ lọc và trả dashboard HTML."""

from datetime import UTC, date, datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from app.error.handlers import LOGIN_ROUTES
from app.modules.identity.facade import Role, SessionPortal
from app.modules.reporting import excel_export, service
from app.modules.reporting.schemas import REPORTING_TIME_ZONE, ReportPeriod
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


def _nice_axis_max(raw_max: int, *, steps: int = 3) -> int:
    if raw_max <= 0:
        return steps * 1_000_000
    magnitude = 10 ** (len(str(raw_max)) - 1)
    step = (Decimal(raw_max) / Decimal(steps * magnitude)).to_integral_value(rounding=ROUND_CEILING)
    return int(step) * steps * magnitude


def _bar_height_percent(amount: int, axis_max: int) -> str:
    if amount <= 0 or axis_max <= 0:
        return "0"
    pct = (Decimal(amount) * Decimal("100") / Decimal(axis_max)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP,
    )
    return str(min(Decimal("100"), pct))


def _heatmap_level(amount: int, max_amount: int) -> int:
    if amount <= 0 or max_amount <= 0:
        return 0
    level = int((Decimal(amount) * Decimal("4") / Decimal(max_amount)).to_integral_value(rounding=ROUND_CEILING))
    return min(4, max(1, level))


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


@router.get(
    "/statistics",
    name="reporting_statistics",
    response_class=HTMLResponse,
    responses={400: {"description": "Năm báo cáo không hợp lệ"}},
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
) -> HTMLResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    is_page_swap = is_htmx and request.headers.get("HX-Target") == "main-content"
    current_year = datetime.now(REPORTING_TIME_ZONE).date().year
    year_error = None

    if year is None:
        selected_year = current_year
    else:
        try:
            selected_year = _parse_year(year)
        except ValueError:
            year_error = "Năm báo cáo không hợp lệ. Vui lòng chọn năm từ 1900 đến 9999."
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
                selected_year = _parse_year(previous_year)
            except ValueError:
                selected_year = current_year

    stats = await service.get_quarterly_statistics(selected_year, reference_year=current_year)
    year_options = sorted({selected_year, *range(max(1900, current_year - 4), current_year + 1)}, reverse=True)

    largest = max(
        (max(row.revenue, row.expense, abs(row.net_profit)) for row in stats.annual_summaries),
        default=0,
    )
    annual_axis_max = _nice_axis_max(largest, steps=3)
    step = annual_axis_max // 3
    smallest_profit = min((row.net_profit for row in stats.annual_summaries), default=0)
    negative_steps = (max(0, -smallest_profit) + step - 1) // step
    below_zero = negative_steps * step
    annual_axis_span = annual_axis_max + below_zero
    annual_ticks = tuple(_format_millions(tick * step) for tick in range(3, -negative_steps - 1, -1))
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
        for row in stats.annual_summaries
    ]

    max_cell = max(
        (q for item in stats.top_products for q in item.quarters),
        default=0,
    )
    product_rows = [
        {
            "rank": index,
            "code": item.code,
            "name": item.name,
            "quarters": [
                {
                    "text": _format_amount(q),
                    "title": _format_vnd(q),
                    "heat": _heatmap_level(q, max_cell),
                }
                for q in item.quarters
            ],
            "total_text": _format_amount(item.total),
            "total_title": _format_vnd(item.total),
        }
        for index, item in enumerate(stats.top_products, start=1)
    ]

    largest_quarter_entry = max(
        (entry.amount for entries in stats.quarter_top_products for entry in entries),
        default=0,
    )
    quarter_axis_max = _nice_axis_max(largest_quarter_entry, steps=4)
    quarter_ticks = tuple(
        _format_millions((quarter_axis_max * step) // 4) for step in range(4, -1, -1)
    )
    quarter_groups = [
        {
            "label": f"Quý {index}",
            "bars": [
                {
                    "rank": rank,
                    "name": entry.name,
                    "code": entry.code,
                    "pct": _bar_height_percent(entry.amount, quarter_axis_max),
                    "vnd": _format_vnd(entry.amount),
                    "color": QUARTER_RANK_COLORS[rank - 1],
                }
                for rank, entry in enumerate(entries, start=1)
            ],
            "empty": not entries,
        }
        for index, entries in enumerate(stats.quarter_top_products, start=1)
    ]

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
            "export_url": f"{request.url_for('reporting_statistics_export').path}?year={stats.year}",
            "oob_statistics_export": is_htmx and request.headers.get("HX-Target") == "statistics-results",
            "year_options": year_options,
            "year_error": year_error,
            "annual_ticks": annual_ticks,
            "annual_zero_pct": annual_zero_pct,
            "annual_bars": annual_bars,
            "product_rows": product_rows,
            "quarter_ticks": quarter_ticks,
            "quarter_groups": quarter_groups,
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
async def statistics_export(year: str | None = None) -> Response:
    current_year = datetime.now(REPORTING_TIME_ZONE).date().year
    try:
        selected_year = current_year if year is None else _parse_year(year)
    except ValueError as error:
        return PlainTextResponse(str(error), status_code=400, headers=_HEADERS)

    stats = await service.get_quarterly_statistics(selected_year, reference_year=current_year)
    try:
        payload = excel_export.build_statistics_xlsx(stats, datetime.now(UTC))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return PlainTextResponse("Không xuất được file Excel.", status_code=500, headers=_HEADERS)

    return Response(
        content=payload,
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            **_HEADERS,
            "Content-Disposition": f'attachment; filename="thong-ke-{stats.year}.xlsx"',
        },
    )
