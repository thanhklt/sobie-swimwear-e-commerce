"""Cửa công khai để xác thực phiên và đọc định danh của module identity."""

from starlette.requests import Request

from .errors import AccountFormError as AccountFormError
from .schemas import AuthenticatedSession, Role, SessionPortal
from .service import account as account_service

__all__ = (
    "AccountFormError",
    "search_accounts",
    "AuthenticatedSession",
    "Role",
    "SessionPortal",
    "account_checkout_profile",
    "account_display_names",
    "account_email",
    "authenticate_session",
    "load_account_summary",
)


async def authenticate_session(
    request: Request, token: str, portal: SessionPortal
) -> AuthenticatedSession | None:
    return await request.app.state.identity.sessions.authenticate_session(token, portal)


async def load_account_summary(request: Request) -> dict | None:
    actor = getattr(request.state, "auth_session", None)
    if actor is None or actor.role != Role.CUSTOMER:
        return None

    account = await request.app.state.identity.account.get_account_details(
        actor.account_key, customers_only=True,
    )
    if account is not None:
        display_name = (account["name"] or "").strip() or (account["email"] or "").split("@", 1)[0] or "Tài khoản"
        request.state.account_summary = {
            "display_name": display_name,
            "initials": "".join(word[0].upper() for word in display_name.split()[-2:]),
            "code": account.get("code", ""),
            "has_password": account.get("has_password", False),
        }
    return account


async def account_email(db, account_key) -> str:
    return await account_service.account_email(db, account_key)


async def account_display_names(db, account_keys) -> dict:
    """Tên tài khoản (hoặc email khi chưa có tên) theo khóa; khóa không tồn tại thì bỏ qua."""
    return await account_service.account_display_names(db, account_keys)


async def account_checkout_profile(db, account_key) -> dict | None:
    """Địa chỉ giao hàng lấy từ hồ sơ account (chưa có sổ địa chỉ riêng)."""
    return await account_service.account_checkout_profile(db, account_key)


# UC-41 – bước 2 (specs/use-cases/search/UC-41-portal-global-search.md)
async def search_accounts(db, q, roles, limit) -> tuple[list[dict], int]:
    from .service import admin

    return await admin.search_accounts(db, q, roles, limit)
