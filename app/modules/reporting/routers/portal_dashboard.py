from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse

from app.database.dependencies import SessionFactoryDep
from app.error.handlers import LOGIN_ROUTES
from app.modules.identity.facade import Role, SessionPortal
from app.modules.reporting.routers._portal import _HEADERS
from app.modules.reporting.schemas import REPORTING_TIME_ZONE, DashboardQuery, ReportPeriod
from app.modules.reporting.services import dashboard as dashboard_service
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/reporting/dashboard")


@router.get(
    "",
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
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[DashboardQuery, Query()],
) -> HTMLResponse:
    is_htmx = request.headers.get("HX-Request") == "true"
    is_page_swap = is_htmx and request.headers.get("HX-Target") == "main-content"
    date_error = None
    today = datetime.now(REPORTING_TIME_ZONE).date()
    current_month = ReportPeriod.current_month(today)

    try:
        period = query.period(current_month)
    except (ValueError, OverflowError):
        date_error = query.error_message
        if is_htmx and not is_page_swap:
            return templates.TemplateResponse(
                request,
                "reporting/portal/_date_error.html",
                {"date_error": date_error},
                status_code=400,
                headers=_HEADERS
                | {"HX-Retarget": "#dashboard-errors", "HX-Reswap": "innerHTML"},
            )
        period = query.previous_period(current_month)

    if is_page_swap:
        template_name = "reporting/portal/dashboard/_dashboard_page.html"
    elif is_htmx:
        template_name = "reporting/portal/dashboard/_dashboard.html"
    else:
        template_name = "reporting/portal/dashboard/dashboard.html"

    return templates.TemplateResponse(
        request,
        template_name,
        {
            "dashboard": await dashboard_service.get_dashboard(session_factory, period),
            "period": period,
            "quick_periods": ReportPeriod.quick_choices(today),
            "form_start_date": (query.from_date or query.report_date or "")
            if date_error
            else period.start_date.strftime("%d/%m/%Y"),
            "form_end_date": (query.to_date or query.report_date or "")
            if date_error
            else period.end_date.strftime("%d/%m/%Y"),
            "date_error": date_error,
            "order_status_labels": dashboard_service.ORDER_STATUS_LABELS,
            "bestseller_limit": dashboard_service.DASHBOARD_BESTSELLERS_LIMIT,
            "active_nav": "overview",
            "oob_sidebar": is_page_swap,
            "report_navigation": True,
            "oob_filter": is_htmx and not is_page_swap and not date_error,
        },
        status_code=400 if date_error else 200,
        headers=_HEADERS,
    )
