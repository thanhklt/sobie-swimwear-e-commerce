"""Danh sách, tạo, sửa và khóa tài khoản trong portal."""

from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from app.database.transaction import transaction
from app.error.exceptions import SessionAccessError
# Import module (không import tên hàm) để tránh vòng import identity ↔ shopping lúc nạp.
from app.modules.shopping import facade as shopping_facade

from ..models import IdentityAccount
from ..repository import AccountRepository, SessionRepository
from ..errors import AccountFormError
from ..schemas import AccountStatus, AuthenticatedSession, Role
from . import _rules
from .account import active_actor, check_contacts, map_account_integrity_error, public_account


class AdminAccountService:
    def __init__(self, accounts: AccountRepository, sessions: SessionRepository, session_factory):
        self.accounts = accounts
        self.sessions = sessions
        self.session_factory = session_factory

    async def list_roles(self) -> list[dict[str, str]]:
        async with self.session_factory() as db:
            roles = await self.accounts.read_roles(db)
            return [{"code": role.role_code, "name": role.role_name} for role in roles]

    async def search_accounts(self, *, roles: tuple[Role, ...], search: str, page: int,
                              status: AccountStatus | None = None, sort: str = "code"):
        size = 20
        async with self.session_factory() as db:
            rows = await self.accounts.read_accounts(
                db, roles=roles, search=search, offset=(page - 1) * size, limit=size + 1, status=status, sort=sort,
            )
            return [public_account(account, Role(role)) for account, role in rows[:size]], len(rows) > size

    async def account_page(self, *, key: UUID, roles: tuple[Role, ...], search: str,
                           status: AccountStatus | None, sort: str) -> int | None:
        async with self.session_factory() as db:
            position = await self.accounts.read_a_account_position(
                db, key=key, roles=roles, search=search, status=status, sort=sort,
            )
            return (position - 1) // 20 + 1 if position is not None else None

    async def count_accounts(self, *, roles: tuple[Role, ...], search: str,
                             status: AccountStatus | None = None) -> int:
        async with self.session_factory() as db:
            return await self.accounts.read_a_account_count(db, roles=roles, search=search, status=status)

    async def account_status_summary(self, *, roles: tuple[Role, ...]) -> dict[str, int]:
        async with self.session_factory() as db:
            total, active, locked = await self.accounts.read_account_counts_by_status(db, roles=roles)
            return {"total": total, "active": active, "locked": locked}

    async def account_overview(self, *, role: Role | None) -> dict:
        async with self.session_factory() as db:
            counts = {
                item.value: await self.accounts.read_account_counts_by_status(db, roles=(item,))
                for item in Role
            }
            rows = await self.accounts.read_accounts_recent(db, role=role, limit=4)
            return {
                "total": sum(item[0] for item in counts.values()),
                "active": sum(item[1] for item in counts.values()),
                "locked": sum(item[2] for item in counts.values()),
                "roles": {key: item[0] for key, item in counts.items()},
                "accounts": [public_account(account, Role(code)) | {
                    "created_at": account.account_created_at,
                } for account, code in rows],
            }

    async def create_managed_account(self, actor: AuthenticatedSession, fields: dict[str, str], password: str) -> None:
        role = self._submitted_role(fields.get("role", ""))
        values = _rules.validate_profile(fields, role, creating=True)
        if message := _rules.password_validation_error(password, password):
            raise AccountFormError("password", message)
        try:
            async with self.session_factory() as db, transaction(db):
                await self.accounts.read_a_role_for_update(db, Role.ADMIN)
                await active_actor(self.accounts, self.sessions, db, actor, (Role.ADMIN,))
                await check_contacts(self.accounts, db, values)
                now = _rules.utc_now()
                account = IdentityAccount(
                    **values,
                    account_role_key=await self.accounts.read_a_role_key(db, role),
                    account_id=await self._allocate_account_code(db, role, values, now),
                    account_hash_password=await self.accounts.read_a_account_password_hash(db, password=password),
                    account_created_at=now,
                )
                key = await self.accounts.create_a_account(db, account)
                if role == Role.CUSTOMER:
                    await shopping_facade.initialize_customer_shopping(db, account_key=key)
        except IntegrityError as exc:
            map_account_integrity_error(exc)

    async def edit_managed_account(self, actor: AuthenticatedSession, key: UUID, fields: dict[str, str]) -> bool:
        try:
            async with self.session_factory() as db, transaction(db):
                admin_key = await self.accounts.read_a_role_for_update(db, Role.ADMIN)
                _, actor_role = await active_actor(self.accounts, self.sessions, db, actor, (Role.ADMIN, Role.EMPLOYEE))
                record = await self.accounts.read_a_account_record_for_update(db, key)
                if record is None:
                    raise AccountFormError("", "Không tìm thấy tài khoản")
                account, previous_role = record
                if actor_role == Role.EMPLOYEE and (previous_role != Role.CUSTOMER or {"email", "role"} & fields.keys()):
                    raise SessionAccessError(status_code=403)
                role = self._submitted_role(fields["role"]) if "role" in fields else previous_role
                changed_role = previous_role != role
                if changed_role and Role.CUSTOMER in (role, previous_role):
                    raise AccountFormError("role", "Không thể chuyển giữa Khách hàng và vai trò nội bộ")
                if changed_role and previous_role == Role.ADMIN and account.account_status == "ACTIVE":
                    await self._require_remaining_admin(db, admin_key, key)

                # Trường bị bỏ qua giữ giá trị hiện tại, kể cả khi chỉ gửi vai trò mới.
                values = _rules.validate_profile(_rules.profile_values(account) | fields, role)
                updates = {column: value for column, value in values.items()
                           if column.removeprefix("account_") in fields}
                await check_contacts(self.accounts, db, updates, key)
                account.sqlmodel_update(updates)
                if changed_role:
                    account.account_id = await self._allocate_account_code(db, role, values, _rules.utc_now())
                    account.account_role_key = await self.accounts.read_a_role_key(db, role)
                    await self.sessions.delete_sessions_for_account(db, key)
                await self.accounts.update_a_account(db, account)
                return changed_role
        except IntegrityError as exc:
            map_account_integrity_error(exc)

    async def set_account_lock(self, actor: AuthenticatedSession, key: UUID, *, locked: bool) -> None:
        async with self.session_factory() as db, transaction(db):
            admin_key = await self.accounts.read_a_role_for_update(db, Role.ADMIN)
            _, actor_role = await active_actor(self.accounts, self.sessions, db, actor, (Role.ADMIN, Role.EMPLOYEE))
            record = await self.accounts.read_a_account_record_for_update(db, key)
            if not record or (actor_role == Role.EMPLOYEE and record[1] != Role.CUSTOMER):
                raise SessionAccessError(status_code=403)
            account, role = record
            if locked and role == Role.ADMIN and account.account_status == "ACTIVE":
                await self._require_remaining_admin(db, admin_key, key)
            account.account_status = "LOCKED" if locked else "ACTIVE"
            await self.accounts.update_a_account(db, account)
            if locked:
                await self.sessions.delete_sessions_for_account(db, key)

    async def _allocate_account_code(self, db, role: Role, values: dict, now) -> str:
        prefix = _rules.account_code_prefix(role)
        if role == Role.CUSTOMER:
            date_part = now.astimezone(ZoneInfo(_rules.VIETNAM_TIMEZONE)).strftime("%Y%m%d")
            body = date_part
        else:
            name = _rules.internal_code_name(values["account_name"])
            birth = values["account_date_of_birth"].strftime("%Y%m%d")
            if not 1 <= len(name) <= 83:
                raise AccountFormError("name", "Họ tên không hợp lệ để cấp mã tài khoản nội bộ")
            body = f"{name}-{birth}"
        suffix = await self.accounts.read_a_account_next_suffix(db, prefix=prefix)
        return f"{prefix}-{body}-{suffix}"

    @staticmethod
    def _submitted_role(value: str) -> Role:
        try:
            return Role(value)
        except ValueError as exc:
            raise AccountFormError("role", "Vai trò không hợp lệ") from exc

    async def _require_remaining_admin(self, db, admin_key: UUID, target: UUID) -> None:
        if not await self.accounts.read_a_account_exists_other_active_admin(db, admin_key, target):
            raise AccountFormError("", "Hệ thống phải còn ít nhất một Admin đang hoạt động")


async def search_accounts(db, q: str, roles: tuple[Role, ...], limit: int) -> tuple[list[dict], int]:
    accounts = AccountRepository()
    sort = "code" if roles == (Role.CUSTOMER,) else "name_asc"
    rows = await accounts.read_accounts(db, roles=roles, search=q, offset=0, limit=limit, sort=sort)
    total = await accounts.read_a_account_count(db, roles=roles, search=q)
    return [
        {
            "key": account.account_key, "code": account.account_id,
            "name": account.account_name, "email": account.account_email,
            "phone": account.account_phone_number, "status": account.account_status,
        }
        for account, _ in rows
    ], total
