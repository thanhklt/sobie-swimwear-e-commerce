"""Schema đầu vào / đầu ra API của module ordering, tách biệt với model lưu trữ."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.shared.web.query import StorefrontPageNumber


class ShippingInfo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")
    phone: str = Field(pattern=r"^\+?[0-9]{8,15}$")
    house_number: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")
    ward: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    city: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")


_ORDER_CODE = r"[0-9A-HJKMNP-TV-Z]{8}"


class OrderCodeParams(BaseModel):
    order_code: str = Field(pattern=rf"^{_ORDER_CODE}$")

    @field_validator("order_code", mode="before")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class StaffInvoiceParams(BaseModel):
    invoice_id: str = Field(pattern=rf"(?i)^HD-{_ORDER_CODE}$")


class StaffInvoiceListQuery(BaseModel):
    q: str = Field(default="", max_length=11)
    page: int = Field(default=1, ge=1)


class CustomerOrdersQuery(BaseModel):
    status: str | None = None
    page: StorefrontPageNumber = 1
    q: str = ""
    days: Literal[7, 30, 90] | None = None

    @field_validator("q")
    @classmethod
    def normalize_search(cls, value: str) -> str:
        return "" if "\x00" in value else value.strip()

    @field_validator("days", mode="before")
    @classmethod
    def normalize_days(cls, value: object) -> int | None:
        return {"7": 7, "30": 30, "90": 90}.get(str(value))


class EmployeeOrdersQuery(BaseModel):
    page: int = Field(default=1, ge=1, le=100_000)


class EmployeeCancellation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


@dataclass(frozen=True, slots=True)
class OrderLine:
    variant_key: UUID
    quantity: int
    unit_price: int
    cost_price: int
    subtotal: int
    product_promotion_key: UUID | None = None


@dataclass(frozen=True, slots=True)
class SalesStats:
    revenue: int
    cost_of_goods: int
    units_by_variant: dict[UUID, int]
    orders_by_status: dict[str, int]


OrderStatus = Literal[
    "PENDING", "CONFIRMED", "AWAITING_PICKUP", "SHIPPING",
    "DELIVERED", "DELIVERY_FAILED", "CANCELLED",
]
TimePreset = Literal[
    "all", "today", "last_7", "last_30", "last_90", "this_month", "last_month", "custom",
]
PaymentFilter = Literal["COD", "QR"]
PaymentMethod = Literal["COD", "QR"]
AmountPreset = Literal[
    "all", "under_500k", "from_500k", "from_1m", "from_2m", "from_5m", "custom",
]
InvoiceSort = Literal["issued_desc", "issued_asc", "total_asc", "total_desc"]
_HCM = ZoneInfo("Asia/Ho_Chi_Minh")


def _blank_to_none(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return value


def _today_hcm() -> date:
    return datetime.now(_HCM).date()


def parse_cancel_reason(reason: str | None) -> str:
    text = (reason or "").strip()
    if not text:
        raise ValueError("Vui lòng nhập lý do hủy.")
    if len(text) > 500:
        raise ValueError("Lý do hủy tối đa 500 ký tự.")
    return text


def _parse_amount_value(value):
    value = _blank_to_none(value)
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Vui lòng nhập số tiền nguyên hợp lệ.")
    if isinstance(value, int):
        if value < 0:
            raise ValueError("Giá trị không được là số âm.")
        return value
    text = str(value).strip()
    if "đ" in text.lower() or "," in text:
        raise ValueError("Vui lòng nhập số tiền nguyên hợp lệ.")
    if text.startswith("-"):
        raise ValueError("Giá trị không được là số âm.")
    cleaned = text.replace(".", "")
    if not cleaned or not cleaned.isdigit():
        raise ValueError("Vui lòng nhập số tiền nguyên hợp lệ.")
    return int(cleaned)


def _normalize_custom_filters(*, preset: str, amount_preset: str, date_from, date_to, amount_from, amount_to):
    if preset != "custom":
        date_from = None
        date_to = None
    if amount_preset != "custom":
        amount_from = None
        amount_to = None
    if preset == "custom":
        today = _today_hcm()
        if date_from is not None and date_from > today:
            raise ValueError("Không được chọn ngày trong tương lai.")
        if date_to is not None and date_to > today:
            raise ValueError("Không được chọn ngày trong tương lai.")
        if date_from is not None and date_to is not None and date_from > date_to:
            raise ValueError("Từ ngày không được lớn hơn Đến ngày.")
    if amount_preset == "custom":
        if amount_from is not None and amount_from < 0:
            raise ValueError("Giá trị không được là số âm.")
        if amount_to is not None and amount_to < 0:
            raise ValueError("Giá trị không được là số âm.")
        if (
            amount_from is not None
            and amount_to is not None
            and amount_from > amount_to
        ):
            raise ValueError("Giá trị từ không được lớn hơn giá trị đến.")
    return date_from, date_to, amount_from, amount_to


class StaffOrdersQuery(BaseModel):
    status: OrderStatus | None = None
    preset: TimePreset = "all"
    date_from: date | None = None
    date_to: date | None = None
    q: str = ""
    page: int = Field(default=1, ge=1)
    amount_preset: AmountPreset = "all"
    amount_from: int | None = None
    amount_to: int | None = None
    payment_method: PaymentMethod | None = None

    @field_validator(
        "status", "date_from", "date_to", "payment_method",
        mode="before",
    )
    @classmethod
    def empty_as_none(cls, value):
        return _blank_to_none(value)

    @field_validator("preset", "amount_preset", mode="before")
    @classmethod
    def empty_preset(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return "all"
        return value

    @field_validator("q")
    @classmethod
    def trim_query(cls, value: str) -> str:
        return value.strip()[:100]

    @field_validator("amount_from", "amount_to", mode="before")
    @classmethod
    def parse_amount(cls, value):
        return _parse_amount_value(value)

    @model_validator(mode="after")
    def normalize_custom(self):
        date_from, date_to, amount_from, amount_to = _normalize_custom_filters(
            preset=self.preset,
            amount_preset=self.amount_preset,
            date_from=self.date_from,
            date_to=self.date_to,
            amount_from=self.amount_from,
            amount_to=self.amount_to,
        )
        self.date_from = date_from
        self.date_to = date_to
        self.amount_from = amount_from
        self.amount_to = amount_to
        return self


class StaffInvoicesQuery(BaseModel):
    q: str = ""
    page: int = Field(default=1, ge=1)
    payment: PaymentFilter | None = None
    preset: TimePreset = "all"
    date_from: date | None = None
    date_to: date | None = None
    amount_preset: AmountPreset = "all"
    amount_from: int | None = None
    amount_to: int | None = None
    sort: InvoiceSort = "issued_desc"
    selected: str | None = None

    @field_validator("payment", "date_from", "date_to", "selected", mode="before")
    @classmethod
    def empty_as_none(cls, value):
        return _blank_to_none(value)

    @field_validator("preset", "amount_preset", mode="before")
    @classmethod
    def empty_preset(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return "all"
        return value

    @field_validator("sort", mode="before")
    @classmethod
    def empty_sort(cls, value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return "issued_desc"
        return value

    @field_validator("q")
    @classmethod
    def trim_query(cls, value: str) -> str:
        return value.strip()[:100]

    @field_validator("selected")
    @classmethod
    def normalize_selected(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = value.strip().upper()
        if not code:
            return None
        return code

    @field_validator("amount_from", "amount_to", mode="before")
    @classmethod
    def parse_amount(cls, value):
        return _parse_amount_value(value)

    @model_validator(mode="after")
    def normalize_custom(self):
        date_from, date_to, amount_from, amount_to = _normalize_custom_filters(
            preset=self.preset,
            amount_preset=self.amount_preset,
            date_from=self.date_from,
            date_to=self.date_to,
            amount_from=self.amount_from,
            amount_to=self.amount_to,
        )
        self.date_from = date_from
        self.date_to = date_to
        self.amount_from = amount_from
        self.amount_to = amount_to
        return self


class StaffCancelBody(BaseModel):
    reason: str

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return parse_cancel_reason(value)
