"""Schema đầu vào / đầu ra của module catalog, tách biệt với model lưu trữ."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.modules.catalog.accessory_groups import ACCESSORY_GROUPS


CatalogGroupKind = Literal["danh-muc", "bo-suu-tap"]


class ProductDetailParams(BaseModel):
    product_id: str = Field(pattern=r"^SP-[0-9]{4}$")


class CatalogGroupParams(BaseModel):
    kind: CatalogGroupKind
    group_key: UUID

    @field_validator("group_key", mode="before")
    @classmethod
    def parse_group_key(cls, value: object) -> object:
        # Giữ các dạng UUID mà URL danh mục và bộ sưu tập đã chấp nhận.
        return UUID(value) if isinstance(value, str) else value


class AccessoryQuery(BaseModel):
    nhom: str | None = None

    @field_validator("nhom")
    @classmethod
    def validate_group(cls, value: str | None) -> str | None:
        if value is not None and value not in ACCESSORY_GROUPS:
            raise ValueError("Nhóm phụ kiện không tồn tại.")
        return value


@dataclass(frozen=True)
class HomeProductCard:
    product_id: str
    name: str
    image_url: str
    price: int
    sale_price: int | None
    discount_percent: int | None
    colors: tuple[str, ...]
    out_of_stock: bool
    detail_url: str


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
    description: str
    image_url: str
    image_alt: str
    url: str


@dataclass(frozen=True)
class HomeCoupon:
    code: str
    discount_percent: int
    minimum_order: int


@dataclass(frozen=True)
class HomePage:
    best_sellers: tuple[HomeProductCard, ...]
    new_arrivals: tuple[HomeProductCard, ...]
    categories: tuple[HomeCategoryTile, ...]
    collection: HomeCollectionBanner | None
    coupon: HomeCoupon | None


<<<<<<< HEAD
@dataclass(frozen=True, slots=True)
class VariantSummary:
    sku: str
    product_code: str
    product_name: str
    sell_price: int | None
=======
@dataclass(frozen=True)
class ProductLink:
    product_id: str
    name: str


@dataclass(frozen=True)
class CatalogProductCard:
    product_id: str
    name: str
    image_url: str | None
    minimum_price: int | None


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
    category_key: UUID
    category: str
    gender: str
    traits: tuple[str, ...]
    images: tuple[str, ...]
    variants: tuple[ProductVariant, ...]
    minimum_price: int | None
    maximum_price: int | None
    accessories: tuple[ProductLink, ...]
    related: tuple[CatalogProductCard, ...]
    size_guide: SizeGuide | None
    accessory_editorial: AccessoryEditorial | None
>>>>>>> 3bd3ecb0a42cdb2b5a9d0e24f1bec09aa393b8e3
