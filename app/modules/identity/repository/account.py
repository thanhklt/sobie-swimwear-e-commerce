"""Truy cập dữ liệu tài khoản."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import case, func, or_, update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.identity import models

from ..models import IdentityAccount, IdentityRole
from ..schemas import Account, AccountStatus, Role


class AccountRepository:
    async def read_roles(self, db: AsyncSession):
        return (await db.exec(select(models.IdentityRole).order_by(models.IdentityRole.role_code))).all()

    async def read_a_account_for_update(self, db: AsyncSession, *, email: str | None = None,
                                        google_sub: str | None = None, account_key: UUID | None = None,
                                        phone: str | None = None) -> Account | None:
        return await self.read_a_account(db, email=email, google_sub=google_sub, account_key=account_key,
                                         phone=phone, for_update=True)

    async def read_a_account(self, db: AsyncSession, *, email: str | None = None,
                           google_sub: str | None = None, account_key: UUID | None = None,
                           phone: str | None = None,
                           for_update: bool = False) -> Account | None:
        query = select(IdentityAccount, IdentityRole.role_code).join(
            IdentityRole, IdentityRole.role_key == IdentityAccount.account_role_key
        )
        if email is not None:
            query = query.where(func.lower(IdentityAccount.account_email) == email.lower())
        elif phone is not None:
            query = query.where(IdentityAccount.account_phone_number == phone)
        elif google_sub is not None:
            query = query.where(IdentityAccount.account_google_sub == google_sub)
        elif account_key is not None:
            query = query.where(IdentityAccount.account_key == account_key)
        else:
            raise ValueError("Account lookup requires an identifier")
        if for_update or account_key is not None:
            query = query.with_for_update(of=IdentityAccount)
        row = (await db.exec(query)).one_or_none()
        if row is None:
            return None
        account, role = row
        return Account(account.account_key, account.account_email, account.account_google_sub,
                       Role(role), account.account_status, account.account_hash_password)

    async def read_a_account_password_matches(self, db: AsyncSession, password: str, password_hash: str | None) -> bool:
        if password_hash is None or len(password.encode('utf-8')) > 72 or '\x00' in password:
            return False
        return (await db.exec(select(func.crypt(password, password_hash) == password_hash))).one()

    async def read_a_account_record_for_update(self, db: AsyncSession, key: UUID):
        return await self.read_a_account_record(db, key, lock=True)

    async def read_a_account_record(self, db: AsyncSession, key: UUID, *, lock: bool = False):
        query = select(IdentityAccount, IdentityRole.role_code).join(
            IdentityRole, IdentityRole.role_key == IdentityAccount.account_role_key
        ).where(IdentityAccount.account_key == key)
        if lock:
            query = query.with_for_update(of=IdentityAccount)
        row = (await db.exec(query)).one_or_none()
        return (row[0], Role(row[1])) if row else None

    async def read_accounts_display_names(self, db: AsyncSession, keys: list[UUID]) -> dict[UUID, str]:
        if not keys:
            return {}
        query = select(
            IdentityAccount.account_key, IdentityAccount.account_name, IdentityAccount.account_email,
        ).where(IdentityAccount.account_key.in_(keys))
        return {
            key: (name or "").strip() or (email or "")
            for key, name, email in (await db.exec(query)).all()
        }

    def _accounts_filter(self, roles: tuple[Role, ...], search: str, status: AccountStatus | None):
        conditions = [IdentityRole.role_code.in_(roles)]
        if status is not None:
            conditions.append(IdentityAccount.account_status == status.value)
        if search:
            conditions.append(or_(
                IdentityAccount.account_name.icontains(search, autoescape=True),
                IdentityAccount.account_email.icontains(search, autoescape=True),
                IdentityAccount.account_phone_number.icontains(search, autoescape=True),
            ))
        return conditions

    def _accounts_ordering(self, sort: str):
        name = func.lower(func.coalesce(IdentityAccount.account_name, IdentityAccount.account_email)).collate("vi-x-icu")
        ordering = name.desc() if sort == "name_desc" else name.asc() if sort == "name_asc" else IdentityAccount.account_id
        return ordering, IdentityAccount.account_id

    async def read_a_account_position(self, db: AsyncSession, *, key: UUID, roles: tuple[Role, ...], search: str,
                               status: AccountStatus | None, sort: str) -> int | None:
        ranked = select(
            IdentityAccount.account_key,
            func.row_number().over(order_by=self._accounts_ordering(sort)).label("position"),
        ).join(IdentityRole, IdentityRole.role_key == IdentityAccount.account_role_key).where(
            *self._accounts_filter(roles, search, status)
        ).subquery()
        return (await db.exec(select(ranked.c.position).where(ranked.c.account_key == key))).one_or_none()

    async def read_accounts(self, db: AsyncSession, *, roles: tuple[Role, ...], search: str, offset: int, limit: int,
                            status: AccountStatus | None = None, sort: str = "code"):
        query = select(IdentityAccount, IdentityRole.role_code).join(
            IdentityRole, IdentityRole.role_key == IdentityAccount.account_role_key
        ).where(*self._accounts_filter(roles, search, status))
        return (await db.exec(query.order_by(*self._accounts_ordering(sort)).offset(offset).limit(limit))).all()

    async def read_a_account_count(self, db: AsyncSession, *, roles: tuple[Role, ...], search: str,
                             status: AccountStatus | None = None) -> int:
        query = select(func.count()).select_from(models.IdentityAccount).join(
            models.IdentityRole, models.IdentityRole.role_key == models.IdentityAccount.account_role_key
        ).where(*self._accounts_filter(roles, search, status))
        return int((await db.exec(query)).one())

    async def read_account_counts_by_status(self, db: AsyncSession, *, roles: tuple[Role, ...]) -> tuple[int, int, int]:
        active_col = func.coalesce(func.sum(case((IdentityAccount.account_status == "ACTIVE", 1), else_=0)), 0)
        locked_col = func.coalesce(func.sum(case((IdentityAccount.account_status == "LOCKED", 1), else_=0)), 0)
        query = select(func.count(IdentityAccount.account_key), active_col, locked_col).join(
            IdentityRole, IdentityRole.role_key == IdentityAccount.account_role_key
        ).where(IdentityRole.role_code.in_(roles))
        total, active, locked = (await db.exec(query)).one()
        return int(total), int(active), int(locked)

    async def read_accounts_recent(self, db: AsyncSession, *, role: Role | None, limit: int):
        query = select(models.IdentityAccount, models.IdentityRole.role_code).join(
            models.IdentityRole, models.IdentityRole.role_key == models.IdentityAccount.account_role_key
        )
        if role is not None:
            query = query.where(models.IdentityRole.role_code == role)
        return (await db.exec(query.order_by(
            models.IdentityAccount.account_created_at.desc(), models.IdentityAccount.account_key.desc()
        ).limit(limit))).all()

    async def read_a_role_for_update(self, db: AsyncSession, role: Role) -> UUID:
        return await self.read_a_role_key(db, role, lock=True)

    async def read_a_role_key(self, db: AsyncSession, role: Role, *, lock: bool = False) -> UUID:
        query = select(IdentityRole.role_key).where(IdentityRole.role_code == role)
        if lock:
            query = query.with_for_update()
        return (await db.exec(query)).one()

    async def read_a_account_exists_other_active_admin(self, db: AsyncSession, role_key: UUID, target: UUID) -> bool:
        query = select(IdentityAccount.account_key).where(
            IdentityAccount.account_role_key == role_key,
            IdentityAccount.account_status == "ACTIVE",
            IdentityAccount.account_key != target,
        ).limit(1)
        return (await db.exec(query)).first() is not None

    async def create_a_account(self, db: AsyncSession, account: IdentityAccount) -> UUID:
        db.add(account)
        await db.flush()
        return account.account_key

    async def update_a_account(self, db: AsyncSession, account: IdentityAccount) -> UUID:
        db.add(account)
        await db.flush()
        return account.account_key

    async def read_a_account_next_suffix(self, db: AsyncSession, *, prefix: str) -> str:
        result = await db.exec(select(func.identity.next_account_suffix(prefix)))
        return result.one()

    async def read_a_account_password_hash(self, db: AsyncSession, *, password: str) -> str:
        result = await db.exec(select(func.crypt(password, func.gen_salt("bf", 10))))
        return result.one()

    async def create_a_account_customer(self, db: AsyncSession, *, account_id: str, email: str,
                              password_hash: str | None, google_sub: str | None,
                              created_at: datetime) -> UUID:
        role = (await db.exec(select(IdentityRole.role_key).where(
            IdentityRole.role_code == "customer"))).one()
        account = IdentityAccount(account_id=account_id, account_role_key=role,
                                  account_email=email, account_hash_password=password_hash,
                                  account_google_sub=google_sub, account_created_at=created_at)
        db.add(account)
        await db.flush()
        return account.account_key

    async def update_a_account_google_sub(self, db: AsyncSession, *, account_key: UUID, google_sub: str) -> None:
        await db.exec(update(IdentityAccount).where(
            IdentityAccount.account_key == account_key
        ).values(account_google_sub=google_sub))
