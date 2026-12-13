from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import LOGIN_ROUTES
from app.modules.identity.facade import Role, SessionPortal
from app.modules.reporting.presenters import charts, excel
from app.modules.reporting.routers._portal import _HEADERS
from app.modules.reporting.schemas import (
    REPORTING_TIME_ZONE,
    PeriodStatistics,
    StatisticsFilters,
    StatisticsQuery,
)
from app.modules.reporting.services import statistics as statistics_service
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/reporting/statistics")
_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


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


@router.get(
    "",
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
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[StatisticsQuery, Query()],
) -> HTMLResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    is_page_swap = is_htmx and request.headers.get("HX-Target") == "main-content"
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_year = today.year
    year_error = None

    try:
        filters = query.parse(current_year=current_year, current_month=today.month)
    except ValueError as error:
        if query.has_invalid_year():
            year_error = "Năm báo cáo không hợp lệ. Vui lòng chọn năm từ 1900 đến 9999."
        else:
            year_error = str(error)
        if is_htmx and not is_page_swap:
            return templates.TemplateResponse(
                request,
                "reporting/portal/_date_error.html",
                {"date_error": year_error},
                status_code=400,
                headers=_HEADERS
                | {"HX-Retarget": "#statistics-errors", "HX-Reswap": "innerHTML"},
            )
        filters = query.fallback(current_year=current_year, current_month=today.month)

    period_stats, stats = await statistics_service.get_statistics_data(
        session_factory,
        filters["year"],
        reference_year=current_year,
        period_type=filters["period_type"],
        group_by=filters["group_by"],
        limit_value=filters["limit"],
        month_count=filters["month_count"],
        start_month=filters["start_month"],
    )

    if is_page_swap:
        template_name = "reporting/portal/statistics/_statistics_page.html"
    elif is_htmx:
        template_name = "reporting/portal/statistics/_statistics.html"
    else:
        template_name = "reporting/portal/statistics/statistics.html"

    return templates.TemplateResponse(
        request,
        template_name,
        {
            "stats": stats,
            "period_stats": period_stats,
            "current_year": current_year,
            "export_url": _statistics_export_url(request, period_stats),
            "export_filename": excel.statistics_export_filename(period_stats),
            "oob_statistics_export": is_htmx and request.headers.get("HX-Target") == "statistics-results",
            **charts.statistics_context(period_stats, current_year),
            "year_error": year_error,
            "oob_sidebar": is_page_swap,
            "report_navigation": True,
        },
        status_code=400 if year_error else 200,
        headers=_HEADERS,
    )


@router.get(
    "/export",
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
    session_factory: SessionFactoryDep,
    query: Annotated[StatisticsFilters, Query()],
) -> Response:
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_year = today.year
    try:
        filters = query.parse(current_year=current_year, current_month=today.month)
    except ValueError as error:
        return PlainTextResponse(str(error), status_code=400, headers=_HEADERS)

    period_stats, _ = await statistics_service.get_statistics_data(
        session_factory,
        filters["year"],
        reference_year=current_year,
        period_type=filters["period_type"],
        group_by=filters["group_by"],
        limit_value=filters["limit"],
        month_count=filters["month_count"],
        start_month=filters["start_month"],
    )
    try:
        payload = excel.build_statistics_xlsx(period_stats, datetime.now(UTC))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return PlainTextResponse("Không xuất được file Excel.", status_code=500, headers=_HEADERS)

    filename = excel.statistics_export_filename(period_stats)
    return Response(
        content=payload,
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            **_HEADERS,
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
