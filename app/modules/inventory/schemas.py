"""Schema đầu vào / đầu ra và enum trạng thái của module inventory."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from itertools import zip_longest
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from starlette.datastructures import FormData

from app.modules.inventory.errors import InventoryError

_MAX_INT4 = 2_147_483_647
_MAX_NUMERIC_12 = 999_999_999_999
_INT_LEXICAL_RE = re.compile(r"^[+-]?[0-9]+$")
_EMAIL_ADAPTER: TypeAdapter[EmailStr] = TypeAdapter(EmailStr)


def _strip_text(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


def _validate_optional_email(value: str) -> str:
    if not value:
        return ""
    try:
        return str(_EMAIL_ADAPTER.validate_python(value))
    except ValidationError as exc:
        raise ValueError(exc.errors()[0]["msg"]) from exc


def _parse_strict_int(value: object) -> int:
    # Reject bool explicitly because bool is a subclass of int in Python.
    if isinstance(value, bool):
        raise ValueError("Value must be an integer, not a boolean")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not _INT_LEXICAL_RE.fullmatch(stripped):
            raise ValueError("Value must be an integer string")
        return int(stripped)
    raise ValueError("Value must be an integer")


TrimmedRequiredName = Annotated[
    str,
    BeforeValidator(_strip_text),
    Field(min_length=1, max_length=255),
]
TrimmedRequiredPhone = Annotated[
    str,
    BeforeValidator(_strip_text),
    Field(min_length=1, max_length=20),
]
TrimmedOptionalEmail = Annotated[
    str,
    BeforeValidator(_strip_text),
    Field(max_length=255),
    AfterValidator(_validate_optional_email),
]
TrimmedOptionalAddress = Annotated[
    str,
    BeforeValidator(_strip_text),
    Field(max_length=255),
]
StrictPositiveInt4 = Annotated[
    int,
    BeforeValidator(_parse_strict_int),
    Field(ge=1, le=_MAX_INT4),
]
StrictNonNegativeVnd = Annotated[
    int,
    BeforeValidator(_parse_strict_int),
    Field(ge=0, le=_MAX_NUMERIC_12),
]
FormText = Annotated[str | None, BeforeValidator(lambda value: value if isinstance(value, str) else None)]


def _uuid(value: str, label: str) -> UUID:
    try:
        return UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise InventoryError(f"{label} không hợp lệ") from exc


class SupplierPath(BaseModel):
    supplier_key: str

    def key(self) -> UUID:
        return _uuid(self.supplier_key, "Nhà cung cấp")


class ReceiptPath(BaseModel):
    receipt_key: str

    def key(self) -> UUID:
        return _uuid(self.receipt_key, "Phiếu nhập")


class _PageQuery(BaseModel):
    page: str = "1"

    def page_number(self) -> int:
        raw = self.page
        if len(raw) > 10 or not raw.isascii() or not raw.isdecimal() or not 1 <= int(raw) <= _MAX_INT4:
            raise InventoryError("Trang không hợp lệ")
        return int(raw)


class SupplierListQuery(_PageQuery):
    q: str = ""


class ReceiptListQuery(_PageQuery):
    status: str | None = None
    supplier_key: str | None = None

    def supplier_filter(self) -> UUID | None:
        return _uuid(self.supplier_key, "Nhà cung cấp") if self.supplier_key else None


class ReceiptStatus(StrEnum):
    """Trạng thái vòng đời phiếu nhập kho."""

    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class StockQuery(BaseModel):
    mode: Literal["products", "list", "status"] = "list"
    status: Literal["", "empty", "low", "available", "warning"] = ""
    q: Annotated[str, BeforeValidator(_strip_text)] = ""
    category_key: UUID | None = None
    sort: Literal["name_asc", "name_desc", "quantity_desc", "quantity_asc"] = "name_asc"
    low_stock: bool = False
    page: int = Field(default=1, ge=1, le=_MAX_INT4)

    @field_validator("category_key", mode="before")
    @classmethod
    def _empty_category(cls, value):
        return None if value == "" else value


class SupplierInput(BaseModel):
    """Dữ liệu đầu vào khi tạo hoặc cập nhật nhà cung cấp (UC-32)."""

    name: TrimmedRequiredName
    phone_number: TrimmedRequiredPhone
    email: TrimmedOptionalEmail = ""
    address: TrimmedOptionalAddress = ""


class ReceiptLineInput(BaseModel):
    """Một dòng chi tiết biến thể trong phiếu nhập kho (UC-33)."""

    variant_key: UUID
    quantity: StrictPositiveInt4
    unit_price: StrictNonNegativeVnd

    @property
    def total_price(self) -> int:
        return self.quantity * self.unit_price

    @model_validator(mode="after")
    def _validate_line_total(self) -> ReceiptLineInput:
        if self.total_price > _MAX_NUMERIC_12:
            raise ValueError(f"Line total must be <= {_MAX_NUMERIC_12}")
        return self


class ReceiptInput(BaseModel):
    """Dữ liệu đầu vào khi lập hoặc sửa phiếu nhập kho nháp (UC-33)."""

    supplier_key: UUID
    lines: list[ReceiptLineInput] = Field(min_length=1)

    @property
    def total_price(self) -> int:
        return sum(line.total_price for line in self.lines)

    @field_validator("lines")
    @classmethod
    def _validate_lines(cls, lines: list[ReceiptLineInput]) -> list[ReceiptLineInput]:
        seen_variants: set[UUID] = set()
        for line in lines:
            if line.variant_key in seen_variants:
                raise ValueError("Duplicate variant_key in receipt lines")
            seen_variants.add(line.variant_key)
        if sum(line.total_price for line in lines) > _MAX_NUMERIC_12:
            raise ValueError(f"Receipt total must be <= {_MAX_NUMERIC_12}")
        return lines


class SupplierForm(BaseModel):
    name: FormText = ""
    phone_number: FormText = ""
    email: FormText = ""
    address: FormText = ""

    def to_input(self) -> SupplierInput:
        return SupplierInput.model_validate(self.model_dump())


class ReceiptForm(BaseModel):
    model_config = ConfigDict(extra="allow")

    supplier_key: FormText = ""
    variant_key: list[FormText] = []
    quantity: list[FormText] = []
    unit_price: list[FormText] = []

    _line_fields: ClassVar = ("variant_key", "quantity", "unit_price")

    @model_validator(mode="before")
    @classmethod
    def _collect_lines(cls, form):
        if isinstance(form, FormData):
            return dict(form) | {field: form.getlist(field) for field in cls._line_fields if field in form}
        return form

    def rows(self) -> list[dict]:
        return [
            dict(zip(self._line_fields, values))
            for values in zip_longest(self.variant_key, self.quantity, self.unit_price, fillvalue="")
        ]

    def to_input(self, lines: list[dict]) -> ReceiptInput:
        if len({len(self.variant_key), len(self.quantity), len(self.unit_price)}) != 1:
            raise InventoryError(
                "Dữ liệu các dòng không đầy đủ",
                field_errors={"lines": "Mỗi dòng phải có biến thể, số lượng và giá nhập"},
            )
        return ReceiptInput(supplier_key=self.supplier_key, lines=lines)


class ConfirmationForm(BaseModel):
    confirm: FormText = None

    def require_confirmation(self) -> None:
        if self.confirm != "yes":
            raise InventoryError("Vui lòng xác nhận thao tác")


@dataclass(frozen=True, slots=True)
class PurchaseTotal:
    supplier_code: str
    supplier_name: str
    amount: int
