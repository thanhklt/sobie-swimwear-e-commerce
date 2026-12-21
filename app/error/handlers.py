"""Chuyển ngoại lệ thành response HTML cho trình duyệt và HTMX.

- Trang thường: 401 có login_route thì chuyển hướng 303 tới trang đăng nhập; còn lại render
  trang lỗi, giữ mã 401 / 403, không cache.
- Request HTMX: 401 có login_route thì trả HX-Redirect; còn lại trả HX-Refresh để trình duyệt
  tải lại cả trang (HTMX mặc định không chèn nội dung response 4xx).
"""

from fastapi import FastAPI
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.routing import NoMatchFound

from app.error.exceptions import SessionAccessError
from app.modules.identity.facade import SessionPortal, authenticate_session
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.security.session import STOREFRONT_SESSION_COOKIE
from app.shared.web.rendering import templates

# [GD] Tên route; module identity (UC-02) và trang chủ (UC-09) đặt đúng các tên này.
LOGIN_ROUTES = {
    SessionPortal.STOREFRONT: "storefront_login",
    SessionPortal.PORTAL: "portal_login",
}
HOME_ROUTES = {
    SessionPortal.STOREFRONT: "root",
    SessionPortal.PORTAL: "portal_home",
}

# Phản hồi gắn với phiên đăng nhập không được cache (BR-GIAIDOAN1, Cache).
_NO_STORE = {"Cache-Control": "no-store"}
_VALIDATION_PAGES: dict[str, tuple[str, str]] = {}

_PAGES = {
    401: (
        "Bạn cần đăng nhập",
        "Phiên đăng nhập đã hết hạn hoặc bạn chưa đăng nhập.",
        LOGIN_ROUTES,
        "Đăng nhập",
    ),
    403: (
        "Không có quyền truy cập",
        "Tài khoản của bạn không được phép xem trang này.",
        HOME_ROUTES,
        "Về trang chủ",
    ),
}


def _path_for(request: Request, route_name: str) -> str | None:
    """Đường dẫn của route theo tên; route chưa đăng ký thì trả None."""
    try:
        return request.url_for(route_name).path
    except NoMatchFound:
        return None


async def session_access_error(request: Request, exc: SessionAccessError) -> Response:
    login_path = _path_for(request, exc.login_route) if exc.login_route else None
    is_htmx = request.headers.get("HX-Request") == "true"

    if is_htmx:
        header = {"HX-Redirect": login_path} if login_path else {"HX-Refresh": "true"}
        return Response(status_code=exc.status_code, headers=header | _NO_STORE)

    if login_path:
        return RedirectResponse(login_path, status_code=303, headers=_NO_STORE)

    title, message, link_routes, link_label = _PAGES[exc.status_code]
    portal = getattr(request.state, "auth_portal", SessionPortal.STOREFRONT)
    return templates.TemplateResponse(
        request,
        "error.html",
        {
            "title": title,
            "message": message,
            "link_path": _path_for(request, link_routes[portal]),
            "link_label": link_label,
        },
        status_code=exc.status_code,
        headers=_NO_STORE,
    )


def register_validation_page(route_name: str, title: str, message: str) -> None:
    _VALIDATION_PAGES[route_name] = (title, message)


async def render_not_found_page(request: Request, title: str, message: str) -> Response:
    is_htmx = request.headers.get("HX-Request") == "true"
    headers = _NO_STORE | {"Referrer-Policy": "strict-origin", "Vary": "HX-Request"}
    await shopping_facade.load_header_counts(request, request.app.state.session_factory)
    if not is_htmx and not hasattr(request.state, "account_summary"):
        await identity_facade.load_account_summary(request, request.app.state.session_factory)
    return templates.TemplateResponse(
        request,
        "components/not_found_fragment.html" if is_htmx else "storefront_not_found.html",
        {"title": title, "message": message, "is_htmx": is_htmx},
        status_code=404,
        headers=headers,
    )


async def request_validation_error(request: Request, exc: RequestValidationError) -> Response:
    route_name = getattr(request.scope.get("route"), "name", None)
    page = _VALIDATION_PAGES.get(route_name)
    if page is None:
        return await request_validation_exception_handler(request, exc)
    return await render_not_found_page(request, *page)


# UC-13 Xem trang giới thiệu, chính sách, FAQ — E1 (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def unmatched_page_not_found(request: Request, exc: HTTPException) -> Response:
    is_htmx = request.headers.get("HX-Request") == "true"
    accepts_html = "text/html" in request.headers.get("Accept", "").lower()
    if "endpoint" in request.scope or not (is_htmx or accepts_html):
        return await http_exception_handler(request, exc)

    if not is_htmx:
        if getattr(request.state, "auth_portal", None) == SessionPortal.PORTAL:
            token = request.cookies.get(STOREFRONT_SESSION_COOKIE)
            request.state.auth_portal = SessionPortal.STOREFRONT
            request.state.auth_session = (
                await authenticate_session(request, token, SessionPortal.STOREFRONT) if token else None
            )
        await shopping_facade.load_header_counts(request, request.app.state.session_factory)
        await identity_facade.load_account_summary(request, request.app.state.session_factory)

    template = "components/not_found_fragment.html" if is_htmx else "storefront_not_found.html"
    return templates.TemplateResponse(
        request,
        template,
        {"is_htmx": is_htmx},
        status_code=404,
        headers={"Cache-Control": "private, no-cache", "Vary": "HX-Request"},
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(SessionAccessError, session_access_error)
    app.add_exception_handler(RequestValidationError, request_validation_error)
    app.add_exception_handler(404, unmatched_page_not_found)
