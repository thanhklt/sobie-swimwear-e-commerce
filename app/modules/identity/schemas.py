"""Kiểu dữ liệu dùng chung của module identity."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, Field


AccountGroup = Literal["all", "employees", "customers"]
AccountStatusFilter = Literal["all", "active", "locked"]


class AccountListQuery(BaseModel):
    notice: str = Field("", exclude=True)
    saved: str = Field("", exclude=True)
    source: str = Field("", exclude=True)
    group: AccountGroup = "all"
    q: str = ""
    page: int | None = None
    role_filter: Literal["all", "customer", "employee", "admin", "internal"] = "all"
    status: AccountStatusFilter = "all"
    sort: Literal["name_asc", "name_desc"] = "name_asc"
    selected: UUID | None = None

    def redirect_params(self):
        values = self.model_dump(mode="json")
        if self.page is None:
            values["page"] = 1
        return {key: value for key, value in values.items() if value is not None}


class AdminOverviewQuery(BaseModel):
    role: Literal["all", "customer", "employee", "admin"] = "all"


def _list_page(value: str) -> int:
    try:
        return max(1, min(int(value), 1_000_000))
    except ValueError:
        return 1


class EmployeeAccountListQuery(BaseModel):
    saved: str = ""
    lock: str = ""
    q: str = ""
    page: int = 1
    status: AccountStatusFilter = "all"
    selected: str = ""

    @classmethod
    def from_navigation(cls, q: str = "", page_raw: str = "1", status_raw: str = "all", selected: str = ""):
        return cls(
            q=q.replace("\x00", "").strip()[:255],
            page=_list_page(page_raw),
            status=status_raw if status_raw in ("active", "locked") else "all",
            selected=selected.strip(),
        )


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


FormText = Annotated[str | None, BeforeValidator(lambda v: v if isinstance(v, str) else None)]


class ProfileForm(BaseModel):
    name: FormText = None
    date_of_birth: FormText = None
    house_number: FormText = None
    ward: FormText = None
    city: FormText = None
    email: FormText = None
    phone_number: FormText = None
    role: FormText = None
    password: FormText = None
    source: FormText = None
    q: FormText = None
    page: FormText = None
    status: FormText = None

    def submission(self, *, include_role: bool = False):
        keys = set(PROFILE_FIELDS)
        if include_role:
            keys.add("role")
        return self.model_dump(include=keys, exclude_none=True), self.password or ""


class LockForm(BaseModel):
    source: FormText = None
    group: FormText = None
    q: FormText = None
    page: FormText = None
    role_filter: FormText = None
    status: FormText = None
    sort: FormText = None
    view: FormText = None
    confirm: FormText = None

    def list_page(self) -> int:
        return _list_page(self.page or "1")


class AccountQuery(BaseModel):
    notice: str = ""
    edit: str = ""
    saved: str = ""
    checkout: str = ""
    q: str | None = None
    page: str | None = None
    status: str | None = None


class LoginQuery(BaseModel):
    return_url: list[str] = []
    password_changed: str = ""
    locked: str = ""
    role_changed: str = ""
    restart: str = ""
    login: str = ""


class CallbackQuery(LoginQuery):
    state: list[str] = []
    code: list[str] = []
    error: list[str] = []

    def parameters(self):
        error = self.error[-1] if self.error else ""
        if any(len(values) > 1 for values in (self.state, self.code, self.error)):
            return "", "", error
        return (self.state or [""])[0], (self.code or [""])[0], error


class LoginForm(BaseModel):
    identifier: str = ""
    password: str = ""


class EmailForm(BaseModel):
    email: str = ""


class OtpForm(BaseModel):
    otp: str = ""


class RegistrationPasswordForm(BaseModel):
    password: str = ""
    password_confirmation: str = ""


class PasswordForm(BaseModel):
    current_password: FormText = None
    password: FormText = None
    password_confirmation: FormText = None


class CheckoutProfile(BaseModel):
    name: str
    phone: str
    house_number: str
    ward: str
    city: str


class ProfileError(BaseModel):
    field: str
    message: str
