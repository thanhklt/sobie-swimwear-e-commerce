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
    "customer_account_sidebar",
)


async def authenticate_session(
    request: Request, token: str, portal: SessionPortal
) -> AuthenticatedSession | None:
    return await request.app.state.identity.sessions.authenticate_session(token, portal)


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


async def customer_account_sidebar(request: Request, account_key) -> dict | None:
    """Đọc hồ sơ khách để render sidebar tài khoản dùng chung trên storefront."""
    return await request.app.state.identity.account.get_account_details(
        account_key, customers_only=True
    )
