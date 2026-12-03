"""Cửa công khai để xác thực phiên và đọc định danh của module identity."""

from starlette.requests import Request

from .repository import AccountRepository
from .schemas import AuthenticatedSession, Role, SessionPortal

__all__ = (
    "AuthenticatedSession",
    "Role",
    "SessionPortal",
    "account_checkout_profile",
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
        display_name = (account["name"] or "").strip() or account["email"].split("@", 1)[0]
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


async def account_checkout_profile(db, account_key) -> dict | None:
    """Địa chỉ giao hàng lấy từ hồ sơ account (chưa có sổ địa chỉ riêng)."""
    row = await AccountRepository().account_record(db, account_key)
    if row is None:
        return None
    account, _role = row
    return {
        "name": (account.account_name or "").strip(),
        "phone": (account.account_phone_number or "").strip(),
        "house_number": (account.account_house_number or "").strip(),
        "ward": (account.account_ward or "").strip(),
        "city": (account.account_city or "").strip(),
        "email": account.account_email,
    }
