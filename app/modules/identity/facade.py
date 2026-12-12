"""Cửa công khai để xác thực phiên và đọc định danh của module identity."""

from starlette.requests import Request

from .repository import AccountRepository
from .schemas import AccountFormError, AuthenticatedSession, Role, SessionPortal
from .service import _rules

__all__ = (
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
    account = await AccountRepository().find_account(db, account_key=account_key)
    return account.email if account is not None else ""


async def account_display_names(db, account_keys) -> dict:
    """Tên tài khoản (hoặc email khi chưa có tên) theo khóa; khóa không tồn tại thì bỏ qua."""
    keys = [key for key in dict.fromkeys(account_keys) if key is not None]
    return await AccountRepository().display_names(db, keys)


async def account_checkout_profile(db, account_key) -> dict | None:
    """Địa chỉ giao hàng lấy từ hồ sơ account (chưa có sổ địa chỉ riêng)."""
    row = await AccountRepository().account_record(db, account_key)
    if row is None:
        return None
    account, _role = row
    fields = _rules.profile_values(account)
    try:
        _rules.validate_profile(fields, Role.CUSTOMER, include_email=False, require_complete=True)
    except AccountFormError:
        complete = False
    else:
        complete = True
    return {
        "name": fields["name"],
        "phone": fields["phone_number"],
        "house_number": fields["house_number"],
        "ward": fields["ward"],
        "city": fields["city"],
        "email": fields["email"],
        "date_of_birth": fields["date_of_birth"],
        "complete": complete,
    }


# UC-41 – bước 2 (specs/use-cases/search/UC-41-portal-global-search.md)
async def search_accounts(db, q, roles, limit) -> tuple[list[dict], int]:
    from .service import admin

    return await admin.search_accounts(db, q, roles, limit)
