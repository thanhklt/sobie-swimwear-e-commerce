"""Tầng Route của module reporting: kiểm tra bộ lọc và trả dashboard HTML."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse

from app.error.handlers import LOGIN_ROUTES
from app.modules.identity.session import Role, SessionPortal
from app.modules.reporting import service
from app.modules.reporting.schemas import REPORTING_TIME_ZONE, ReportPeriod
from app.shared.web.rendering import templates
from app.shared.web.session import STAFF_REPORTING_PREFIX, require_roles

router = APIRouter(prefix=STAFF_REPORTING_PREFIX)
_HEADERS = {"Cache-Control": "no-store", "Vary": "HX-Request"}
_DATE_ERROR = (
    "Ngày bắt đầu phải nhỏ hơn ngày kết thúc. Nhập ngày theo định dạng dd/mm/yyyy."
)
_SINGLE_DATE_ERROR = "Ngày báo cáo không hợp lệ. Hãy chọn một ngày hoặc một khoảng ngày."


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
            if is_htmx:
                return templates.TemplateResponse(
                    request,
                    "reporting/_date_error.html",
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

    return templates.TemplateResponse(
        request,
        "reporting/_dashboard.html" if is_htmx else "reporting/dashboard.html",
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
        },
        status_code=400 if date_error else 200,
        headers=_HEADERS,
    )
