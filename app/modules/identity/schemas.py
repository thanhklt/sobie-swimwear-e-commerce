"""Kiểu dữ liệu và lỗi dùng chung của module identity."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


AccountGroup = Literal["all", "employees", "customers"]
AccountStatusFilter = Literal["all", "active", "locked"]


class AccountListQuery(BaseModel):
    group: AccountGroup = "all"
    q: str = ""
    page: int = 1
    role_filter: Literal["all", "customer", "employee", "admin", "internal"] = "all"
    status: AccountStatusFilter = "all"
    sort: Literal["name_asc", "name_desc"] = "name_asc"
    selected: UUID | None = None


class AdminOverviewQuery(BaseModel):
    role: Literal["all", "customer", "employee", "admin"] = "all"


class EmployeeAccountListQuery(BaseModel):
    q: str = ""
    page: int = 1
    status: AccountStatusFilter = "all"
    selected: str = ""


class AccountParams(BaseModel):
    account_key: UUID


class Role(StrEnum):
    CUSTOMER = "customer"
    EMPLOYEE = "employee"
    ADMIN = "admin"


class SessionPortal(StrEnum):
    STOREFRONT = "storefront"
    PORTAL = "portal"


@dataclass(frozen=True, slots=True)
class AuthenticatedSession:
    session_key: UUID
    account_key: UUID
    role: Role
    display_name: str = field(default="", compare=False)
    email: str = field(default="", compare=False)


class AccountStatus(StrEnum):
    ACTIVE = "ACTIVE"
    LOCKED = "LOCKED"


@dataclass(frozen=True, slots=True)
class Account:
    account_key: UUID
    email: str
    google_sub: str | None
    role: Role
    status: str
    password_hash: str | None = None


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    stage: str = "email"
    message: str = ""
    email: str = ""
    field: str = ""
    status: int = 200
    location: str = ""
    session_token: str = ""
    otp_locked: bool = False
    checkout: bool = False
    return_url: str | None = None
    resend_after: int = 0
    login: bool = False


PROFILE_FIELDS = {
    "name": ("Họ tên", 255),
    "date_of_birth": ("Ngày sinh", 10),
    "house_number": ("Số nhà", 255),
    "ward": ("Phường/xã", 100),
    "city": ("Tỉnh/thành phố", 255),
    "email": ("Email", 255),
    "phone_number": ("Số điện thoại", 20),
}


class AccountFormError(Exception):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
