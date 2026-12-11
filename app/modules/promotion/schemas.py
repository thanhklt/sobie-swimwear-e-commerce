"""Schema kiểm tra dữ liệu đầu vào / đầu ra cho module promotion (AGENTS.md Mục 3)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

PromotionType = Literal["PRODUCT", "ORDER", "CODE"]
PromotionStatus = Literal["ENABLED", "DISABLED"]
PromotionDisplayStatus = Literal["Sắp diễn ra", "Đang hiệu lực", "Đã kết thúc"]


class HomeOrderForm(BaseModel):
    """Kiểm tra thứ tự hiển thị voucher trên trang chủ (UC-30 AC-12)."""

    home_order_no: int | None = Field(default=None, gt=0, le=2_147_483_647)

    @field_validator("home_order_no", mode="before")
    @classmethod
    def normalize_home_order(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return None
            if not value.isascii() or not value.isdecimal():
                raise ValueError("Thứ tự trên trang chủ phải là số nguyên dương")
        return value


class PromotionBase(HomeOrderForm):
    """Các cột người dùng nhập được, chặn trước các ràng buộc CHECK của DB."""

    promotion_type: PromotionType
    discount_percentage: Decimal = Field(gt=0, lt=100, max_digits=5, decimal_places=2)
    product_id: str | None = Field(default=None, max_length=10)
    threshold_price: int | None = Field(default=None, ge=0, le=999_999_999_999)
    quantity: int | None = Field(default=None, gt=0, le=2_147_483_647)
    code: str | None = Field(default=None, min_length=1, max_length=50)
    start_date: date | None = None
    end_date: date | None = None


class PromotionCreate(PromotionBase):
    """Body thêm mới chương trình khuyến mãi (UC-28 / UC-29 / UC-30)."""


class Promotion(PromotionBase):
    """Bản ghi khuyến mãi đầy đủ gồm khóa và cột hệ thống sinh."""

    model_config = ConfigDict(from_attributes=True)

    promotion_key: UUID
    promotion_id: str = Field(pattern=r"^KM-[0-9]{4}$")
    promotion_used_amount: int = Field(ge=0)
    promotion_status: PromotionStatus


class ProductSizePrice(BaseModel):
    """Giá gốc và giá sau giảm của một kích cỡ sản phẩm."""

    size: str
    original_price: int
    discounted_price: int


class PromotionView(BaseModel):
    """Dòng hiển thị trên danh sách quản trị khuyến mãi."""

    promotion_id: str
    promotion_type: PromotionType
    status: PromotionDisplayStatus
    discount_percentage: Decimal
    product_id: str | None = None
    product_name: str | None = None
    original_min_price: int | None = None
    original_max_price: int | None = None
    discounted_min_price: int | None = None
    discounted_max_price: int | None = None
    size_prices: list[ProductSizePrice] = Field(default_factory=list)
    code: str | None = None
    threshold_price: int | None = None
    quantity: int | None = None
    home_order_no: int | None = None
    used_amount: int
    is_exhausted: bool = False
    is_home_eligible: bool = False
    start_date: datetime | None = None
    end_date: datetime | None = None


class PromotionListQuery(BaseModel):
    """Tham số lọc và sắp xếp danh sách tại GET /admin/promotions."""

    kind: str = Field(default="", max_length=20)
    q: str = Field(default="", max_length=100)
    status: str = Field(default="", max_length=30)
    home: str = Field(default="", max_length=20)
    sort: str = Field(default="", max_length=30)
    date_from: str = Field(default="", max_length=20)
    date_to: str = Field(default="", max_length=20)
    error: str = Field(default="", max_length=500)
    notice: str = Field(default="", max_length=300)
    field: str = Field(default="", max_length=50)


class HomeVoucherOrderBatch(BaseModel):
    """Danh sách mã chương trình KM-xxxx của voucher hiển thị trên trang chủ theo thứ tự."""

    promotion_ids: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("promotion_ids", mode="before")
    @classmethod
    def normalize_ids(cls, value):
        if value is None:
            return []
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in value:
            item = str(raw or "").strip().upper()
            if not item:
                continue
            if item in seen:
                raise ValueError("Danh sách thứ tự trang chủ không được chứa voucher trùng lặp.")
            seen.add(item)
            cleaned.append(item)
        return cleaned


class PromotionIdParams(BaseModel):
    """Tham số đường dẫn cho thao tác ngừng / kết thúc khuyến mãi."""

    promotion_id: str = Field(min_length=1, max_length=20)


class DiscountQuote(BaseModel):
    """Kết quả tính mức giảm đơn hàng theo UC-31."""

    subtotal: int
    product_discount: int
    selected_discount: int
    selected_source: Literal["ORDER", "CODE", "NONE"]
    selected_promotion_id: str | None = None
    selected_promotion_label: str
    selected_promotion_key: UUID | str | None = None
    notice: str | None = None
    voucher_error: bool = False
    requires_reconfirm: bool | None = None
