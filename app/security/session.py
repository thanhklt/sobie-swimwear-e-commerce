"""Xác thực phiên theo cổng và kiểm tra vai trò dành cho các route."""

from collections.abc import Awaitable, Callable
from collections.abc import Set as AbstractSet

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.error.exceptions import SessionAccessError
from app.modules.identity.facade import (
    AuthenticatedSession,
    Role,
    SessionPortal,
    authenticate_session,
)
from app.security.origin import has_allowed_origin, origin_rejected

STAFF_REPORTING_PREFIX = "/api/v1/reporting/staff"
STOREFRONT_SESSION_COOKIE = "storefront_session"
PORTAL_SESSION_COOKIE = "portal_session"
# BR-GIAIDOAN1 — Xác thực: chống CSRF bằng SameSite=Lax + Origin, không dùng CSRF token.
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class SessionMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        *,
        api_prefix: str,
        origin_exempt_paths: AbstractSet[str] = frozenset(),
        public_path_prefixes: tuple[str, ...] = (),
        portal_path_prefixes: tuple[str, ...] = (),
    ) -> None:
        super().__init__(app)
        self.portal_prefix = f"{api_prefix}/identity/portal"
        self.catalog_portal_prefix = f"{api_prefix}/catalog/staff"
        # Route phương án B (docs/plans/route-contract-b.md): mọi trang và JSON của portal nằm dưới
        # /portal và /api/v1/portal. Các prefix cũ phía dưới chỉ giữ tạm trong lúc chuyển từng module.
        self.portal_prefixes = (
            "/portal",
            f"{api_prefix}/portal",
            self.portal_prefix,
            self.catalog_portal_prefix,
            STAFF_REPORTING_PREFIX,
            *portal_path_prefixes,
        )
        # Chỉ dành cho request máy-máy không có Origin (ví dụ webhook SePay).
        self.origin_exempt_paths = origin_exempt_paths
        self.public_path_prefixes = public_path_prefixes

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        path = request.url.path
        root_path = request.scope.get("root_path", "").rstrip("/")
        if root_path and (path == root_path or path.startswith(f"{root_path}/")):
            path = path[len(root_path) :] or "/"

        # Reject before authenticating or renewing a session and before dispatching to a route.
        if (
            request.method in _WRITE_METHODS
            and path.rstrip("/") not in self.origin_exempt_paths
            and not has_allowed_origin(request)
        ):
            return origin_rejected()

        # Static assets do not require session lookup or renewal.
        if path.startswith(self.public_path_prefixes):
            request.state.auth_portal = SessionPortal.STOREFRONT
            request.state.auth_session = None
            return await call_next(request)

        if any(
            path == prefix or path.startswith(f"{prefix}/")
            for prefix in self.portal_prefixes
        ):
            cookie_name, portal = PORTAL_SESSION_COOKIE, SessionPortal.PORTAL
        else:
            cookie_name, portal = STOREFRONT_SESSION_COOKIE, SessionPortal.STOREFRONT

        token = request.cookies.get(cookie_name)
        request.state.auth_portal = portal
        request.state.auth_session = (
            await authenticate_session(request, token, portal) if token else None
        )
        return await call_next(request)


def require_roles(
    *roles: Role, login_route: str | None = None
) -> Callable[[Request], Awaitable[AuthenticatedSession]]:
    """Tạo dependency cấp quyền cho đúng các vai trò route khai báo."""
    if not roles:
        raise ValueError("Cần ít nhất một vai trò.")

    async def check_role(request: Request) -> AuthenticatedSession:
        session = getattr(request.state, "auth_session", None)
        if session is None:
            raise SessionAccessError(status_code=401, login_route=login_route)
        if session.role not in roles:
            raise SessionAccessError(status_code=403)
        return session

    return check_role
