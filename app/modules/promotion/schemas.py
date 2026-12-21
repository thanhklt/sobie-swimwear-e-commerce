"""Schema kiểm tra dữ liệu đầu vào / đầu ra cho module promotion (AGENTS.md Mục 3)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

PromotionType = Literal["PRODUCT", "ORDER", "CODE"]
PromotionStatus = Literal["ENABLED", "DISABLED"]
PromotionDisplayStatus = Literal["Sắp diễn ra", "Đang hiệu lực", "Đã kết thúc"]


def _form_text(value: object) -> str | None:
    """Ô form không phải chuỗi (ví dụ file tải lên) coi như không gửi giá trị, thay vì trả 422."""
    return value if isinstance(value, str) else None


# Mọi giá trị của một ô form theo thứ tự gửi. Danh sách giữ đúng cách đọc cũ bằng parse_qs:
# lấy giá trị đầu tiên và phân biệt ô gửi rỗng ([""]) với ô không gửi ([]).
FormValues = list[Annotated[str | None, BeforeValidator(_form_text)]]


class CampaignBase(BaseModel):
    """Các cột người dùng nhập khi tạo chiến dịch khuyến mãi."""

    campaign_name: str = Field(min_length=1, max_length=255)
    campaign_description: str | None = Field(default=None, max_length=2000)
    budget_amount: int = Field(gt=0, le=999_999_999_999)
    start_date: date
    end_date: date


class CampaignCreate(CampaignBase):
    """Body thêm mới chiến dịch khuyến mãi."""


class Campaign(CampaignBase):
    """Bản ghi chiến dịch khuyến mãi đầy đủ gồm khóa và cột hệ thống sinh."""

    model_config = ConfigDict(from_attributes=True)

    campaign_key: UUID
    campaign_id: str = Field(pattern=r"^CD-[0-9]{4}$")
    campaign_used_amount: int = Field(ge=0)
    campaign_status: PromotionStatus


class CampaignView(BaseModel):
    """Thông tin chiến dịch hiển thị trên portal Nhân viên."""

    campaign_id: str
    campaign_name: str
    campaign_description: str | None = None
    status: PromotionDisplayStatus
    budget_amount: int
    used_amount: int
    remaining_amount: int
    is_exhausted: bool = False
    can_add_promotions: bool = False
    start_date: datetime
    end_date: datetime
    promotion_count: int = 0
    product_count: int = 0
    order_count: int = 0
    code_count: int = 0


class CampaignIdParams(BaseModel):
    """Tham số đường dẫn cho thao tác ngừng chiến dịch."""

    campaign_id: str = Field(min_length=1, max_length=20)


class CampaignForm(BaseModel):
    """Form tạo / kiểm tra chiến dịch khuyến mãi trên portal."""

    campaign_name: FormValues = []
    campaign_description: FormValues = []
    budget_amount: FormValues = []
    start_date: FormValues = []
    end_date: FormValues = []
    return_to: FormValues = []

    def service_form(self) -> dict[str, Any]:
        return {name: values[0] for name, values in self if values}


class CampaignEndForm(BaseModel):
    """Form ngừng chiến dịch khuyến mãi."""

    return_to: FormValues = []

    def return_to_value(self) -> str | None:
        return self.return_to[0] if self.return_to else None


class CampaignValidation(BaseModel):
    """JSON trả về khi kiểm tra form tạo chiến dịch hợp lệ trước popup xác nhận."""

    valid: bool


class CampaignRedirect(BaseModel):
    """JSON trả về khi tạo chiến dịch thành công."""

    redirect: str
    campaign_id: str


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
    """Các cột người dùng nhập được khi thêm khuyến mãi vào chiến dịch."""

    campaign_id: str = Field(pattern=r"^CD-[0-9]{4}$")
    promotion_type: PromotionType
    discount_percentage: Decimal = Field(gt=0, lt=100, max_digits=5, decimal_places=2)
    product_id: str | None = Field(default=None, max_length=10)
    threshold_price: int | None = Field(default=None, ge=0, le=999_999_999_999)
    quantity: int | None = Field(default=None, gt=0, le=2_147_483_647)
    code: str | None = Field(default=None, min_length=1, max_length=50)


class PromotionCreate(PromotionBase):
    """Body thêm mới chương trình khuyến mãi thuộc một chiến dịch (UC-28 / UC-29 / UC-30)."""


class Promotion(PromotionBase):
    """Bản ghi khuyến mãi đầy đủ gồm khóa và cột hệ thống sinh."""

    model_config = ConfigDict(from_attributes=True)

    promotion_key: UUID
    promotion_campaign_key: UUID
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
    campaign_id: str = ""
    campaign_name: str = ""
    campaign_budget_amount: int | None = None
    campaign_used_amount: int | None = None
    campaign_is_exhausted: bool = False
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
    """Tham số lọc và sắp xếp danh sách tại GET /portal/promotion/promotions."""

    campaign: str = Field(default="", max_length=20)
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
    selected_campaign_key: UUID | str | None = None
    selected_campaign_id: str | None = None
    notice: str | None = None
    voucher_error: bool = False
    requires_reconfirm: bool | None = None


class PromotionForm(BaseModel):
    """Form tạo / kiểm tra khuyến mãi: POST /portal/promotion/promotions/new và
    POST /api/v1/portal/promotion/promotions/validate (UC-28, UC-29, UC-30)."""

    campaign_id: FormValues = []
    promotion_type: FormValues = []
    discount_percentage: FormValues = []
    product_id: FormValues = []
    product_batch: FormValues = []
    threshold_price: FormValues = []
    quantity: FormValues = []
    code: FormValues = []
    start_date: FormValues = []
    end_date: FormValues = []
    home_order_no: FormValues = []

    def service_form(self) -> dict[str, Any]:
        """Giá trị đầu của từng ô đã gửi; thêm `product_ids` khi gửi theo nhóm hoặc nhiều mã sản phẩm."""
        form: dict[str, Any] = {name: values[0] for name, values in self if values}
        if self.product_batch or len(self.product_id) > 1:
            form["product_ids"] = list(self.product_id)
        return form


class PromotionEndForm(BaseModel):
    """Form kết thúc khuyến mãi: `return_to` là URL danh sách đang xem để quay về."""

    return_to: FormValues = []

    def return_to_value(self) -> str | None:
        return self.return_to[0] if self.return_to else None


class VoucherHomeOrderForm(BaseModel):
    """Form đặt hoặc gỡ thứ tự trang chủ của một voucher (UC-30 AC-12)."""

    home_order_no: FormValues = []
    return_to: FormValues = []

    def home_order_no_value(self) -> str | None:
        """Giá trị đầu của `home_order_no`; ném KeyError khi form không gửi ô này."""
        if not self.home_order_no:
            raise KeyError("home_order_no")
        return self.home_order_no[0]


class HomeVoucherOrderForm(BaseModel):
    """Form lưu hàng loạt thứ tự voucher trên trang chủ (UC-30 AC-12)."""

    promotion_id: FormValues = []
    home_order_version: FormValues = []
    return_to: FormValues = []

    def expected_version(self) -> str | None:
        return self.home_order_version[0] if self.home_order_version else ""


class PromotionList(BaseModel):
    """JSON của GET /portal/promotion/promotions khi `Accept: application/json`.

    `home_order_version` chỉ có ở tab voucher (kind=CODE); dump với `exclude_unset=True`.
    """

    promotions: list[dict[str, Any]]
    campaigns: list[dict[str, Any]] | None = None
    home_order_version: str | None = None


class PromotionRedirect(BaseModel):
    """JSON trả về khi tạo khuyến mãi theo nhóm sản phẩm thành công."""

    redirect: str


class PromotionConflicts(BaseModel):
    """Mã sản phẩm không còn áp dụng được → lý do (HTTP 409)."""

    conflicts: dict[str, str]


class PromotionFieldErrors(BaseModel):
    """Lỗi theo từng trường của form tạo khuyến mãi; `_form` là lỗi chung."""

    errors: dict[str, str]


class PromotionBatchPreview(BaseModel):
    """Kết quả kiểm tra tạo theo nhóm: giá gốc và giá sau giảm theo size của từng sản phẩm."""

    valid: bool
    products: list[dict[str, Any]]


class PromotionValidation(BaseModel):
    """Kết quả kiểm tra trước popup xác nhận; `price_summary` chỉ có với khuyến mãi sản phẩm hợp lệ.

    Dump với `exclude_unset=True`.
    """

    valid: bool
    price_summary: dict[str, Any] | None = None
