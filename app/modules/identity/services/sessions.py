"""Đăng nhập bằng mật khẩu, xác thực, cấp và thu hồi phiên."""

from secrets import token_urlsafe

from app.database.transaction import transaction

from ..repository import accounts, challenges, sessions
from ..schemas import Account, AuthenticatedSession, RegistrationResult, SessionPortal
from . import _rules


async def authenticate_session(
    session_factory,
    token: str, portal: SessionPortal
) -> AuthenticatedSession | None:
    """Xác thực cookie phía server và gia hạn phiên còn hiệu lực."""
    if not token:
        return None

    allowed_roles, lifetime = _rules.SESSION_POLICIES[portal]
    seen_at = _rules.utc_now()
    token_hash = _rules.hash_token(token)

    async with session_factory() as db, transaction(db):
        return await sessions.update_a_session_expiry(
            db,
            token_hash=token_hash,
            allowed_roles=allowed_roles,
            seen_at=seen_at,
            expires_at=seen_at + lifetime,
        )


async def login_with_password(
    session_factory, identifier: str, password: str, portal: SessionPortal, client_ip: str
) -> RegistrationResult:
    ip_key = _rules.hash_token(client_ip)
    if await challenges.update_a_challenge_password_attempts(ip_key) > 5:
        return RegistrationResult(message="Quá nhiều lần đăng nhập. Vui lòng thử lại sau.", status=429)
    identifier = identifier.strip()
    if not identifier or not password:
        field = "identifier" if not identifier else "password"
        return RegistrationResult(message="Vui lòng điền thông tin đăng nhập.", field=field, status=400)
    rejected = RegistrationResult(message="Thông tin đăng nhập không đúng", status=401)
    if len(identifier) > 255 or "\x00" in identifier:
        return rejected
    if "@" in identifier:
        try:
            lookup = {"email": _rules.normalize_email(identifier)}
        except ValueError:
            lookup = {"email": identifier}
    else:
        lookup = {"phone": identifier}
    allowed_roles, _ = _rules.SESSION_POLICIES[portal]
    async with session_factory() as db, transaction(db):
        account = await accounts.read_a_account_for_update(db, **lookup)
        if not account or not await accounts.read_a_account_password_matches(db, password, account.password_hash):
            return rejected
        if account.role not in allowed_roles:
            return rejected
        if account.status != "ACTIVE":
            return RegistrationResult(message="Tài khoản đã bị khóa", status=403)
        token = await issue_session(db, account, portal)
        return RegistrationResult(stage="signed_in", session_token=token)


async def logout(session_factory, token: str | None, portal: SessionPortal) -> None:
    if not token:
        return
    roles, _ = _rules.SESSION_POLICIES[portal]
    async with session_factory() as db, transaction(db):
        await sessions.delete_a_session_for_portal(db, _rules.hash_token(token), roles)


async def issue_session(db, account: Account, portal: SessionPortal) -> str:
    token = token_urlsafe(32)
    created_at = _rules.utc_now()
    _, lifetime = _rules.SESSION_POLICIES[portal]
    await sessions.create_a_session(
        db,
        account_key=account.account_key,
        token_hash=_rules.hash_token(token),
        created_at=created_at,
        expires_at=created_at + lifetime,
    )
    return token
