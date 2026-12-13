"""Biểu thức truy vấn dùng chung cho sản phẩm, biến thể và phân loại."""

from sqlalchemy import func, or_
from sqlmodel import select

from app.modules.catalog import models


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _product_keyword(keyword: str, *, staff: bool):
    escaped = _escape_like(keyword)
    pattern = func.unaccent(f"%{escaped}%")
    target = models.Product.product_id if staff else func.coalesce(models.Product.product_description, "")
    return or_(
        func.unaccent(models.Product.product_name).ilike(pattern, escape="\\"),
        func.unaccent(target).ilike(pattern, escape="\\"),
    )


def _product_sell_prices():
    return (
        select(
            func.min(models.Variant.variant_sell_price).label("min_price"),
            func.max(models.Variant.variant_sell_price).label("max_price"),
        )
        .where(
            models.Variant.variant_product_key == models.Product.product_key,
            models.Variant.variant_sell_price > 0,
        )
        .correlate(models.Product)
        .lateral("prices")
    )
