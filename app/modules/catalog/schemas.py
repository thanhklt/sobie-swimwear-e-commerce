"""Schema đầu vào / đầu ra của module catalog, tách biệt với model lưu trữ."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID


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


CatalogGroupKind = Literal["danh-muc", "bo-suu-tap"]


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


@dataclass(frozen=True)
class ProductDetail:
    key: UUID
    product_id: str
    name: str
    description: str | None
    category_key: UUID
    category: str
    gender: str
    features: tuple[str, ...]
    story: tuple[str, ...]
    images: tuple[str, ...]
    variants: tuple[ProductVariant, ...]
    minimum_price: int | None
    maximum_price: int | None
    accessories: tuple[ProductLink, ...]
