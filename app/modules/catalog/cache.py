"""Typed Redis payloads for storefront catalog data."""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TypeVar
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter, field_serializer
from redis.exceptions import RedisError

from app.modules.catalog.schemas import CatalogGroup, HomeCoupon
from app.redis.engine import get_redis

PRODUCTS = "catalog:products"
TAXA = "catalog:taxa"
HOME_VOUCHERS = "catalog:home_vouchers"
TTL = 3600
REDIS_ERRORS = (RedisError, OSError, RuntimeError)

_logger = logging.getLogger(__name__)
T = TypeVar("T")


class Taxon(BaseModel):
    key: UUID
    name: str


class Collection(Taxon):
    banner_image: str
    banner_description: str | None
    home_order_no: int | None


class Taxa(BaseModel):
    categories: list[Taxon]
    collections: list[Collection]
    genders: list[Taxon]
    sizes: list[Taxon]
    navigation: tuple[CatalogGroup, ...]


class CardVariant(BaseModel):
    variant_key: UUID
    size_name: str
    in_stock: bool


class Product(BaseModel):
    product_key: UUID
    product_id: str
    product_name: str
    product_description: str | None
    product_created_at: AwareDatetime
    image: str | None
    categories: list[Taxon]
    gender: Taxon
    collections: list[Taxon]
    size_keys: frozenset[UUID]
    sellable_size_keys: frozenset[UUID]
    variants: list[CardVariant]
    min_price: int = Field(gt=0)
    max_price: int = Field(gt=0)
    discount_percent: Decimal | None
    sale_by_size: bool = False
    out_of_stock: bool

    @field_serializer("product_created_at", when_used="json")
    def serialize_created_at(self, value: datetime) -> str:
        return value.astimezone(UTC).isoformat()


PRODUCT_LIST = TypeAdapter(list[Product])
TAXONOMIES = TypeAdapter(Taxa)
VOUCHERS = TypeAdapter(tuple[HomeCoupon, ...])


async def read(key: str, codec: TypeAdapter[T]) -> T | None:
    try:
        payload = await get_redis().get(key)
        return None if payload is None else codec.validate_json(payload)
    except (*REDIS_ERRORS, ValueError, TypeError) as exc:
        _logger.warning("Redis GET %s failed: %s", key, exc)
        return None


async def write(key: str, codec: TypeAdapter[T], data: T, *, ttl: int = TTL) -> None:
    try:
        await get_redis().set(key, codec.dump_json(data), ex=ttl)
    except (*REDIS_ERRORS, ValueError, TypeError) as exc:
        _logger.warning("Redis SET %s failed: %s", key, exc)


async def invalidate(*keys: str) -> None:
    try:
        await get_redis().delete(*keys)
    except REDIS_ERRORS as exc:
        _logger.warning("Redis DEL %s failed: %s", ", ".join(keys), exc)


def voucher_ttl(until_boundary: timedelta | None) -> int:
    if until_boundary is None:
        return TTL
    return max(1, min(TTL, until_boundary // timedelta(seconds=1)))
