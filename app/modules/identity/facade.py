"""Cửa công khai để xác thực phiên và đọc định danh của module identity."""

from starlette.requests import Request

from .repository import AccountRepository
from .schemas import AccountFormError, AuthenticatedSession, Role, SessionPortal
from .service import _rules

__all__ = (
    "AuthenticatedSession",
    "Role",
    "SessionPortal",
    "account_checkout_profile",
    "account_email",
    "authenticate_session",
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
