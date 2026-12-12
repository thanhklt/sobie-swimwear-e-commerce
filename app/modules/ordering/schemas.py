"""Schema đầu vào / đầu ra API của module ordering, tách biệt với model lưu trữ."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from app.shared.web.query import StorefrontPageNumber


def _form_text(value: object) -> str | None:
    """Ô form không phải chuỗi (ví dụ file tải lên) coi như không gửi, thay vì trả 422."""
    return value if isinstance(value, str) else None


# Giá trị chuỗi thô của form: router tự kiểm tra như trước, không để FastAPI trả 422.
FormText = Annotated[str | None, BeforeValidator(_form_text)]


class ShippingInfo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")
    phone: str = Field(pattern=r"^\+?[0-9]{8,15}$")
    house_number: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")
    ward: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    city: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")


_ORDER_CODE = r"[0-9A-HJKMNP-TV-Z]{8}"


class StaffInvoiceParams(BaseModel):
    invoice_id: str = Field(pattern=rf"(?i)^HD-{_ORDER_CODE}$")


class OrderCodeParams(BaseModel):
    order_code: str = Field(pattern=rf"^{_ORDER_CODE}$")

    @field_validator("order_code", mode="before")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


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


class EmployeeCancellation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


# --- Đầu vào route storefront (R-SCHEMA) -------------------------------------------------


class CheckoutQuery(BaseModel):
    """Query của GET /checkout: mã voucher khách vừa nhập (`voucher` ưu tiên hơn `voucher_code`)."""

    voucher: str | None = None
    voucher_code: str | None = None

    def voucher_value(self) -> str | None:
        raw = self.voucher or self.voucher_code
        return (raw or "").strip() or None


class VoucherForm(BaseModel):
    """Ô voucher của form POST (`voucher_code` ưu tiên hơn `voucher`)."""

    voucher_code: FormText = None
    voucher: FormText = None

    def voucher_value(self) -> str | None:
        raw = self.voucher_code or self.voucher
        return raw.strip() if raw else None


class DiscountPreviewForm(VoucherForm):
    """Form của POST /api/v1/storefront/ordering/discount-preview; khách vãng lai gửi kèm giỏ."""

    variant_key: list[FormText] = []
    quantity: list[FormText] = []

    def guest_items(self) -> list[tuple[UUID, int]]:
        """Các dòng giỏ của khách vãng lai; dữ liệu sai thì ném ValueError (router trả 400)."""
        variants, quantities = self.variant_key, self.quantity
        if len(variants) != len(quantities) or len(variants) > 100:
            raise ValueError
        items = []
        for variant, quantity in zip(variants, quantities):
            if not isinstance(quantity, str) or not re.fullmatch(r"[0-9]{1,10}", quantity):
                raise ValueError
            count = int(quantity)
            if not 0 < count <= 2_147_483_647:
                raise ValueError
            items.append((UUID(str(variant)), count))
        return items


class CheckoutPlaceForm(VoucherForm):
    """Form của POST /checkout/cod và /checkout/qr: người nhận và báo giá khách đã xem."""

    name: FormText = None
    phone: FormText = None
    house_number: FormText = None
    ward: FormText = None
    city: FormText = None
    quoted_subtotal: FormText = None
    quoted_discount: FormText = None
    quoted_source: FormText = None
    quote_token: FormText = None

    def shipping(self) -> dict[str, str]:
        """Thông tin người nhận như khách đã nhập; service kiểm tra bằng ShippingInfo."""
        return {field: getattr(self, field) or "" for field in ShippingInfo.model_fields}

    def previous_quote(self) -> dict | None:
        subtotal, discount, source = self.quoted_subtotal, self.quoted_discount, self.quoted_source
        if source not in ("NONE", "ORDER", "CODE") or not all(
            isinstance(value, str) and value.isascii() and value.isdecimal()
            for value in (subtotal, discount)
        ):
            return None
        try:
            return {
                "subtotal": int(subtotal), "selected_discount": int(discount), "selected_source": source,
                "quote_token": self.quote_token,
            }
        except ValueError:
            return None


class CustomerOrderDetailParams(BaseModel):
    """Mã đơn trên URL chi tiết đơn của khách; mã sai định dạng vẫn ra trang 404 của danh sách đơn."""

    order_code: str


class CustomerOrderDetailQuery(BaseModel):
    """Cờ báo kết quả hủy đơn sau redirect (UC-22)."""

    cancelled: str | None = None
    cancel_error: str | None = None


# --- Đầu ra JSON (R-SCHEMA-OUT) -------------------------------------------------------------


class DiscountPreview(BaseModel):
    """Báo giá xem trước UC-31 cho ngăn giỏ và checkout."""

    subtotal: int
    quote_token: str | None
    original_subtotal: int
    product_discount: int
    has_blocked_lines: bool
    shipping_fee: int
    discount_amount: int
    selected_source: str
    discount_label: str | None
    discount_notice: str | None
    total_price: int
    voucher_code: str
    cart_count: int
    items: list[dict[str, Any]]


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
    page: int | None = Field(default=None, ge=1)
    amount_preset: AmountPreset = "all"
    amount_from: int | None = None
    amount_to: int | None = None
    payment_method: PaymentMethod | None = None
    selected: str | None = Field(default=None, max_length=32)

    @field_validator(
        "status", "date_from", "date_to", "payment_method", "page", "selected",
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
    page: int | None = Field(default=None, ge=1)
    payment: PaymentFilter | None = None
    preset: TimePreset = "all"
    date_from: date | None = None
    date_to: date | None = None
    amount_preset: AmountPreset = "all"
    amount_from: int | None = None
    amount_to: int | None = None
    sort: InvoiceSort = "issued_desc"
    selected: str | None = None

    @field_validator("page", "payment", "date_from", "date_to", "selected", mode="before")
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


# --- Đầu vào route portal (R-SCHEMA) -------------------------------------------------------
# Query thô của trang danh sách: mọi ô là chuỗi tùy chọn nên FastAPI không trả 422. Router kiểm tra
# lại bằng StaffOrdersQuery / StaffInvoicesQuery và hiện lỗi ngay trên trang như trước.


class StaffOrderFlashQuery(BaseModel):
    """Cờ báo kết quả thao tác trên đơn sau redirect (UC-22, UC-23, UC-40)."""

    notice: str | None = None
    error: str | None = None
    cancel_error: str | None = None
    cancelled: str | None = None

    def flash_items(self) -> list[tuple[str, str]]:
        keys = ("notice", "error", "cancel_error", "cancelled")
        return [(key, getattr(self, key)) for key in keys if getattr(self, key) is not None]


_STAFF_ORDER_LIST_KEYS = (
    "status", "payment_method", "preset", "date_from", "date_to",
    "amount_preset", "amount_from", "amount_to", "q", "page", "selected",
)


class StaffOrdersPageQuery(StaffOrderFlashQuery):
    """Query thô của GET /portal/ordering/orders."""

    status: str | None = None
    payment_method: str | None = None
    preset: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    amount_preset: str | None = None
    amount_from: str | None = None
    amount_to: str | None = None
    q: str | None = None
    page: str | None = None
    selected: str | None = None

    def list_items(self) -> list[tuple[str, str]]:
        """Bộ lọc, trang, đơn đang chọn và cờ `cancelled`; bỏ thông báo một lần (notice, error, cancel_error)."""
        keys = (*_STAFF_ORDER_LIST_KEYS, "cancelled")
        return [(key, getattr(self, key)) for key in keys if getattr(self, key) is not None]


class StaffOrderActionForm(BaseModel):
    """Form xác nhận / bàn giao: `next` là URL danh sách đang xem để quay về."""

    next_url: str = Field("", alias="next")


class StaffOrderCancelForm(StaffOrderActionForm):
    reason: str = ""


class StaffInvoicesPageQuery(BaseModel):
    """Query thô của GET /portal/ordering/invoices."""

    q: str | None = None
    page: str | None = None
    payment: str | None = None
    preset: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    amount_preset: str | None = None
    amount_from: str | None = None
    amount_to: str | None = None
    sort: str | None = None
    selected: str | None = None
