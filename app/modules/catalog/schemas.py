"""Schema đầu vào / đầu ra của module catalog, tách biệt với model lưu trữ."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import (
    BaseModel, BeforeValidator, Field, StringConstraints, ValidationError, field_validator, model_validator,
)
from pydantic_core import PydanticCustomError

from app.shared.web.query import StorefrontPageNumber

CatalogGroupKind = Literal["danh-muc", "bo-suu-tap"]


class ProductDetailParams(BaseModel):
    product_id: str = Field(pattern=r"^SP-[0-9]{4}$")


class QuickAddOption(BaseModel):
    variant_key: UUID
    label: str | None
    in_stock: bool


@dataclass(frozen=True)
class HomeProductCard:
    product_id: str
    name: str
    image_url: str
    price: int
    sale_price: int | None
    discount_percent: Decimal | None
    colors: tuple[str, ...]
    out_of_stock: bool
    detail_url: str
    quick_add: tuple[QuickAddOption, ...] = ()
    max_price: int | None = None
    max_sale_price: int | None = None


@dataclass(frozen=True)
class HomeCategoryTile:
    label_lines: tuple[str, ...]
    image_url: str
    image_alt: str
    url: str

    @property
    def name(self) -> str:
        return " ".join(self.label_lines)


@dataclass(frozen=True)
class HomeCollectionBanner:
    name: str
    description: str | None
    image_url: str
    image_alt: str
    url: str


@dataclass(frozen=True)
class HomeCoupon:
    code: str
    discount_percent: Decimal
    minimum_order: int


@dataclass(frozen=True)
class HomePage:
    best_sellers: tuple[HomeProductCard, ...] = ()
    new_arrivals: tuple[HomeProductCard, ...] = ()
    categories: tuple[HomeCategoryTile, ...] = ()
    collections: tuple[HomeCollectionBanner, ...] = ()
    coupons: tuple[HomeCoupon, ...] = ()


@dataclass(frozen=True, slots=True)
class VariantSummary:
    sku: str
    product_code: str
    product_name: str
    sell_price: int | None


@dataclass(frozen=True)
class ProductLink:
    product_id: str
    name: str


@dataclass(frozen=True)
class CatalogGroup:
    key: UUID
    name: str
    kind: CatalogGroupKind


@dataclass(frozen=True)
class ProductVariant:
    key: UUID
    size: str
    price: int | None
    stock: int
    sale_price: int | None = None


class SizeGuide(BaseModel):
    title: str
    accent: str = "SOBIE"
    tag: str = ""
    intro: str
    tip: str = ""
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    measure_label: str = "Cách đo:"
    measure: str
    show_fit_note: bool = False


class AccessoryEditorial(BaseModel):
    label: str
    wash: str
    care: str


@dataclass(frozen=True)
class ProductDetail:
    key: UUID
    product_id: str
    name: str
    description: str | None
    category_key: UUID | None
    category: str | None
    gender: str
    traits: tuple[str, ...]
    images: tuple[str, ...]
    variants: tuple[ProductVariant, ...]
    minimum_price: int | None
    maximum_price: int | None
    accessories: tuple[ProductLink, ...]
    related: tuple[HomeProductCard, ...]
    size_guide: SizeGuide | None
    accessory_editorial: AccessoryEditorial | None
    minimum_sale_price: int | None = None
    maximum_sale_price: int | None = None
    discount_percent: Decimal | None = None


TaxonomyKind = Literal["categories", "collections"]
InfoPageSlug = Literal["about", "policy", "faq", "size-guide"]
ProductStatus = Literal["ACTIVE", "INACTIVE"]
ProductSort = Literal["newest", "price_asc", "price_desc", "name_asc", "name_desc"]
MAX_PRICE = 999_999_999_999
MAX_GALLERY_ORDER = 2_147_483_647


class CatalogError(Exception):
    def __init__(self, message: str, status: int = 400, *, errors: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or {}


def _blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


def _ascii_digits(value: object) -> object:
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value) is None:
        raise ValueError("Chỉ chấp nhận chữ số từ 0 đến 9")
    return value


def _price_input(value: object) -> object:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value) is None:
        raise ValueError("Giá phải có từ 1 đến 12 chữ số")
    return value


def _price_bound(value: object) -> object:
    if isinstance(value, str):
        value = _blank_to_none(value.strip())
    return _price_input(value)


def _sell_price(value: object) -> object:
    value = _blank_to_none(value)
    if isinstance(value, str):
        if re.fullmatch(r"[0-9]+", value) is None:
            raise ValueError("Giá bán phải là số nguyên lớn hơn 0")
        if len(value) > 12:
            raise PydanticCustomError("catalog_sell_price_limit", "Giá vượt giới hạn cho phép")
    return value


def _image_url(value: str) -> str:
    try:
        parts = urlsplit(value)
        is_http = parts.scheme in {"http", "https"} and parts.hostname and parts.username is None
    except ValueError:
        raise PydanticCustomError("catalog_image_url", "URL ảnh không hợp lệ") from None
    is_static = value.startswith("/static/") and not parts.scheme and not parts.netloc
    if len(value) > 500 or not (is_http or is_static):
        raise PydanticCustomError(
            "catalog_image_url", "Ảnh phải là URL http/https hoặc đường dẫn /static/",
        )
    return value


_optional_uuid = Annotated[UUID | None, BeforeValidator(_blank_to_none)]
_page_number = Annotated[int, Field(ge=1), BeforeValidator(_ascii_digits)]
_price_range_bound = Annotated[int | None, Field(ge=0, le=MAX_PRICE), BeforeValidator(_price_bound)]
_sell_price_value = Annotated[int | None, Field(ge=1, le=MAX_PRICE), BeforeValidator(_sell_price)]
_gallery_order = Annotated[int, Field(ge=1, le=MAX_GALLERY_ORDER), BeforeValidator(_ascii_digits)]
_stripped = Annotated[str, StringConstraints(strip_whitespace=True)]


class SearchQuery(BaseModel):
    q: str = ""
    category: list[str] = Field(default_factory=list)
    collection: list[str] = Field(default_factory=list)
    group: str = ""
    gender: str = ""
    size: str = ""
    exclude_accessories: bool = False
    best_sellers: Literal["week"] | None = None
    sort: Annotated[ProductSort | None, BeforeValidator(_blank_to_none)] = None
    page: StorefrontPageNumber = 1
    min_price: _price_range_bound = None
    max_price: _price_range_bound = None

    @model_validator(mode="after")
    def validate_price_range(self) -> Self:
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise PydanticCustomError(
                "catalog_price_range", "Giá tối thiểu không được lớn hơn giá tối đa",
                {"field": "min_price"},
            )
        return self

    @field_validator("q")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        return value.strip()[:100]


class StaffProductListQuery(BaseModel):
    q: str = ""
    category_key: Annotated[UUID | None, BeforeValidator(_blank_to_none)] = None
    status: Annotated[ProductStatus | None, BeforeValidator(_blank_to_none)] = None
    page: _page_number = 1

    @field_validator("q")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        return value.strip()[:100]


TaxonomySort = Literal["name_asc", "name_desc", "count_asc", "count_desc"]


class TaxonomySearchQuery(BaseModel):
    q: str = ""

    @field_validator("q")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        return " ".join(value.split())


class TaxonomyDetailQuery(TaxonomySearchQuery):
    page: _page_number = 1


class TaxonomyListQuery(TaxonomyDetailQuery):
    availability: Literal["all", "with_products", "empty"] = "all"
    home: Literal["all", "shown", "hidden"] = "all"
    sort: TaxonomySort | None = None
    category_key: Annotated[UUID | None, BeforeValidator(_blank_to_none)] = None
    collection_key: Annotated[UUID | None, BeforeValidator(_blank_to_none)] = None
    collection_page: _page_number = 1
    product_q: str = ""
    product_status: Literal["all", "active", "inactive"] = "all"

    @field_validator("product_q")
    @classmethod
    def normalize_product_query(cls, value: str) -> str:
        return cls.normalize_query(value)


class TaxonomyEditQuery(TaxonomyListQuery):
    source: Literal["list", "detail"] = "list"


class TaxonomyCandidatesQuery(TaxonomySearchQuery):
    category_key: Annotated[UUID | None, BeforeValidator(_blank_to_none)] = None


class TaxonomyKindParams(BaseModel):
    kind: TaxonomyKind


class ProductKeyParams(BaseModel):
    product_key: UUID


class TaxonomyItemParams(TaxonomyKindParams):
    key: UUID


class ProductBase(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    description: str = ""
    gender_key: UUID


class ProductCreate(ProductBase):
    size_key: list[UUID] = Field(min_length=1)
    image_url: list[_stripped] = Field(default_factory=list)

    @field_validator("image_url")
    @classmethod
    def validate_images(cls, urls: list[str]) -> list[str]:
        return [_image_url(url) for url in urls if url]


class ProductUpdate(ProductBase):
    pass


class TaxonomyNameForm(BaseModel):
    name: str = Field(min_length=1)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return " ".join(value.split()) if isinstance(value, str) else value


class CategoryCreateForm(TaxonomyNameForm):
    product_key: list[UUID] = Field(default_factory=list)


class CollectionForm(TaxonomyNameForm):
    banner_image: UploadFile | None = None
    banner_description: Annotated[str | None, Field(max_length=300), BeforeValidator(_blank_to_none)] = None


class CollectionCreateForm(CollectionForm):
    banner_image: UploadFile
    product_key: list[UUID] = Field(default_factory=list)


class CollectionHomeOrderForm(BaseModel):
    collection_key: list[UUID] = Field(default_factory=list, max_length=5)

    @field_validator("collection_key")
    @classmethod
    def unique_keys(cls, keys: list[UUID]) -> list[UUID]:
        if len(keys) != len(set(keys)):
            raise PydanticCustomError("catalog_collection_home_duplicate", "Không chọn trùng bộ sưu tập")
        return keys


class ConfirmForm(BaseModel):
    confirm: Literal["yes"]


class TaxonomyProductsForm(BaseModel):
    product_key: list[UUID] = Field(min_length=1)


class TaxonomyProductsRemoveForm(TaxonomyProductsForm, ConfirmForm):
    pass


class ProductStatusForm(BaseModel):
    status: ProductStatus


class GalleryForm(BaseModel):
    gallery_key: list[_optional_uuid] = Field(default_factory=list)
    image_url: list[_stripped] = Field(default_factory=list)
    order_no: list[_gallery_order] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def align_rows(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value
        keys = value.get("gallery_key", [])
        urls = value.get("image_url", [])
        orders = value.get("order_no", [])
        if not all(isinstance(values, (list, tuple)) for values in (keys, urls, orders)):
            return value

        count = max(len(keys), len(urls))
        if keys and len(keys) != count:
            raise PydanticCustomError(
                "catalog_gallery_alignment", "Danh sách khóa ảnh không hợp lệ", {"field": "gallery_key"},
            )
        if urls and len(urls) != count:
            raise PydanticCustomError(
                "catalog_gallery_alignment", "Danh sách URL ảnh không hợp lệ", {"field": "image_url"},
            )
        if len(orders) != count:
            raise PydanticCustomError("catalog_gallery_order", "Thiếu thứ tự ảnh", {"field": "order_no"})

        rows = [
            (key, url, order)
            for key, url, order in zip(keys or [None] * count, urls or [""] * count, orders)
            if _blank_to_none(key) is not None or _blank_to_none(url) is not None
        ]
        return {
            **value,
            "gallery_key": [row[0] for row in rows],
            "image_url": [row[1] for row in rows],
            "order_no": [row[2] for row in rows],
        }

    @field_validator("image_url")
    @classmethod
    def validate_images(cls, urls: list[str]) -> list[str]:
        return [_image_url(url) if url else "" for url in urls]

    @model_validator(mode="after")
    def validate_order_and_keys(self) -> Self:
        if sorted(self.order_no) != list(range(1, len(self.order_no) + 1)):
            raise PydanticCustomError(
                "catalog_gallery_order", "Thứ tự ảnh phải liên tiếp từ 1, không trùng",
                {"field": "order_no"},
            )
        keys = [key for key in self.gallery_key if key is not None]
        if len(keys) != len(set(keys)):
            raise PydanticCustomError(
                "catalog_gallery_key", "Khóa ảnh không được trùng", {"field": "gallery_key"},
            )
        return self


class VariantBatchForm(BaseModel):
    size_key: list[UUID] = Field(min_length=1)


class SizePriceForm(BaseModel):
    size_key: list[UUID] = Field(default_factory=list)
    sell_price: list[_sell_price_value] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_sizes(self) -> Self:
        if not self.size_key or len(self.size_key) != len(self.sell_price) or len(set(self.size_key)) != len(self.size_key):
            raise PydanticCustomError(
                "catalog_size_prices", "Danh sách size/giá không hợp lệ", {"field": "size_key"},
            )
        return self


_FIELD_MESSAGES = {
    "name": "Tên bắt buộc, tối đa 255 ký tự",
    "description": "Mô tả không hợp lệ",
    "status": "Trạng thái không hợp lệ",
    "confirm": "Cần xác nhận xóa",
    "order_no": "Thứ tự ảnh phải là số nguyên dương",
    "sell_price": "Giá bán phải là số nguyên lớn hơn 0",
    "sort": "Sắp xếp không hợp lệ",
    "page": "Trang phải là số nguyên",
    "min_price": "Khoảng giá phải là số nguyên VND từ 0 đến 999999999999",
    "max_price": "Khoảng giá phải là số nguyên VND từ 0 đến 999999999999",
    "group": "Nhóm phụ kiện không tồn tại",
    "kind": "Không tìm thấy loại phân loại",
    "slug": "Không tìm thấy trang",
}


def field_errors(exc: ValidationError | RequestValidationError) -> dict[str, str]:
    errors = {}
    for error in exc.errors():
        loc = error["loc"]
        if loc and loc[0] in {"query", "path", "body"}:
            loc = loc[1:]
        field = str(loc[0]) if loc else "form"
        code = error["type"]
        if code.startswith("catalog_"):
            field = error.get("ctx", {}).get("field", field)
            message = error["msg"]
        elif field == "page" and code == "greater_than_equal":
            message = "Trang phải là số nguyên dương"
        elif field == "banner_image" and code == "missing":
            message = "Vui lòng chọn ảnh banner"
        elif field == "collection_key" and code == "too_long":
            message = "Chỉ chọn tối đa 5 bộ sưu tập"
        elif field == "size_key" and code in {"missing", "too_short"}:
            message = "Vui lòng chọn size"
        elif field == "sell_price" and code == "less_than_equal":
            message = "Giá vượt giới hạn cho phép"
        elif field in _FIELD_MESSAGES:
            message = _FIELD_MESSAGES[field]
        elif field == "key" or field.endswith("_key"):
            message = "Khóa không hợp lệ"
        else:
            message = "Dữ liệu không hợp lệ"
        if field == "sell_price" and len(loc) > 1 and isinstance(loc[1], int):
            field = f"{field}.{loc[1]}"
        errors.setdefault(field, message)
    return errors
