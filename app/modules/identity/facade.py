"""Cửa công khai để xác thực phiên và đọc định danh của module identity."""

from starlette.requests import Request

from .repository import AccountRepository
from .schemas import AuthenticatedSession, Role, SessionPortal

__all__ = (
    "AuthenticatedSession",
    "Role",
    "SessionPortal",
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
