"""Schema đầu vào / đầu ra API của module ordering, tách biệt với model lưu trữ."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
