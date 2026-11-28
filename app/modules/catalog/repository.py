"""Tầng Repository của module catalog: truy vấn các bảng do module sở hữu:
- catalog.category
- catalog.collection
- catalog.gender
- catalog.size
- catalog.color
- catalog.product
- catalog.product_collection
- catalog.variant
- catalog.gallery

Không truy vấn bảng của module khác.
"""

from uuid import UUID

from sqlalchemy import text
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog.models import GalleryImage, Product, ProductVariant
from app.modules.catalog.schemas import VariantSummary


async def lock_products_and_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> set[UUID]:
    parent_keys = select(ProductVariant.variant_product_key).where(
        ProductVariant.variant_key.in_(variant_keys)
    )
    await db.exec(
        select(Product.product_key)
        .where(Product.product_key.in_(parent_keys))
        .order_by(Product.product_key)
        .with_for_update()
    )
    variants = await db.exec(
        select(ProductVariant.variant_key)
        .where(ProductVariant.variant_key.in_(variant_keys))
        .order_by(ProductVariant.variant_key)
        .with_for_update()
    )
    return set(variants)


async def get_variants(
    db: AsyncSession, variant_keys: set[UUID]
) -> dict[UUID, VariantSummary]:
    statement = (
        select(
            ProductVariant.variant_key,
            ProductVariant.variant_id,
            Product.product_id,
            Product.product_name,
            ProductVariant.variant_sell_price,
        )
        .select_from(ProductVariant)
        .join(Product, ProductVariant.variant_product_key == Product.product_key)
        .where(ProductVariant.variant_key.in_(tuple(variant_keys)))
    )
    result = await db.exec(statement)
    return {
        variant_key: VariantSummary(
            sku,
            product_code,
            product_name,
            int(sell_price) if sell_price is not None else None,
        )
        for variant_key, sku, product_code, product_name, sell_price in result
    }


async def get_product_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    statement = (
        select(Product.product_id, GalleryImage.gallery_url)
        .select_from(Product)
        .join(GalleryImage, GalleryImage.gallery_product_key == Product.product_key)
        .where(Product.product_id.in_(product_codes), GalleryImage.gallery_order_no == 1)
    )
    return {code: url for code, url in await db.exec(statement)}


async def find_cart_variants(db, variant_keys):
    rows = await db.execute(text("""
        SELECT v.variant_key, v.variant_id, p.product_name,
               (v.variant_status = 'ACTIVE' AND p.product_status = 'ACTIVE'
                AND v.variant_sell_price IS NOT NULL) AS sellable
        FROM catalog.variant v
        JOIN catalog.product p ON p.product_key = v.variant_product_key
        WHERE v.variant_key = ANY(:variant_keys)
    """), {"variant_keys": list(variant_keys)})
    return {row.variant_key: row for row in rows}
