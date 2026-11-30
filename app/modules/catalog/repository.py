"""Tầng Repository của module catalog: truy vấn các bảng do module sở hữu:
- catalog.category
- catalog.collection
- catalog.gender
- catalog.size
- catalog.product
- catalog.product_collection
- catalog.variant
- catalog.gallery

Không truy vấn bảng của module khác.
"""

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import Uuid, and_, any_, bindparam, case, false, func, literal, or_, text, union_all
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog.schemas import CatalogGroupKind


def _product_cards_query(condition: ColumnElement[bool]):
    """Tạo câu truy vấn dùng chung từ điều kiện cố định của repository."""
    image_url = (
        select(models.Gallery.gallery_url)
        .where(models.Gallery.gallery_product_key == models.Product.product_key)
        .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
        .limit(1)
        .correlate(models.Product)
        .scalar_subquery()
    )
    minimum_price = (
        select(func.min(models.Variant.variant_sell_price))
        .where(
            models.Variant.variant_product_key == models.Product.product_key,
            models.Variant.variant_status == "ACTIVE",
        )
        .correlate(models.Product)
        .scalar_subquery()
    )
    return select(
        models.Product.product_id,
        models.Product.product_name,
        image_url.label("gallery_url"),
        minimum_price.label("minimum_price"),
    ).where(models.Product.product_status == "ACTIVE", condition).order_by(models.Product.product_id)


_ACCESSORY_CATEGORY_KEY = (
    select(models.Category.category_key)
    .where(models.Category.category_name == "Phụ kiện")
    .scalar_subquery()
)
_ACCESSORY_FILTER = models.Product.product_category_key == _ACCESSORY_CATEGORY_KEY
_SIZE_ORDER = {"XXS": 1, "XS": 2, "S": 3, "M": 4, "L": 5, "XL": 6, "2XL": 7, "XXL": 7, "3XL": 8}
_GROUP_COLUMNS = {
    "danh-muc": (models.Category.category_key, models.Category.category_name),
    "bo-suu-tap": (models.Collection.collection_key, models.Collection.collection_name),
}


class CatalogRepository:
    async def find_product(self, db: AsyncSession, product_id: str):
        query = select(
            models.Product.product_key,
            models.Product.product_id,
            models.Product.product_name,
            models.Product.product_description,
            models.Category.category_key,
            models.Category.category_name,
            models.Product.product_gender_key,
            models.Gender.gender_name,
        ).join(
            models.Category, models.Category.category_key == models.Product.product_category_key,
        ).join(
            models.Gender, models.Gender.gender_key == models.Product.product_gender_key,
        ).where(models.Product.product_id == product_id, models.Product.product_status == "ACTIVE")
        return (await db.exec(query)).one_or_none()

    async def find_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool) -> UUID | None:
        query = select(models.Product.product_key).where(models.Product.product_id == product_id)
        if not include_inactive:
            query = query.where(models.Product.product_status == "ACTIVE")
        return (await db.exec(query.with_for_update(read=True))).one_or_none()

    async def find_product_images(self, db: AsyncSession, product_key: UUID) -> tuple[str, ...]:
        query = (
            select(models.Gallery.gallery_url)
            .where(models.Gallery.gallery_product_key == product_key)
            .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
        )
        return tuple(await db.exec(query))

    async def find_product_variants(self, db: AsyncSession, product_key: UUID):
        size_rank = case(_SIZE_ORDER, value=func.split_part(models.Size.size_name, " ", 1), else_=9)
        query = select(
            models.Variant.variant_key,
            models.Variant.variant_status,
            models.Variant.variant_sell_price,
            models.Size.size_name,
        ).join(
            models.Size, models.Size.size_key == models.Variant.variant_size_key,
        ).where(models.Variant.variant_product_key == product_key).order_by(
            size_rank, func.length(models.Size.size_name), models.Size.size_name, models.Variant.variant_id,
        )
        return (await db.exec(query)).all()

    async def list_accessories(self, db: AsyncSession):
        query = select(models.Product.product_id, models.Product.product_name).join(
            models.Category, models.Category.category_key == models.Product.product_category_key,
        ).where(
            models.Category.category_name == "Phụ kiện", models.Product.product_status == "ACTIVE",
        ).order_by(models.Product.product_id)
        return (await db.exec(query)).all()

    async def list_accessories_by_group(self, db: AsyncSession, name_patterns: tuple[str, ...]):
        name_filter = or_(false(), *(models.Product.product_name.ilike(pattern) for pattern in name_patterns))
        query = _product_cards_query(and_(_ACCESSORY_FILTER, name_filter))
        return (await db.exec(query)).all()

    async def list_accessory_cards(self, db: AsyncSession):
        return (await db.exec(_product_cards_query(_ACCESSORY_FILTER))).all()

    async def list_related_products(
        self, db: AsyncSession, product_key: UUID, *, category_key: UUID, gender_key: UUID,
    ):
        collection_keys = select(models.ProductCollection.product_collection_collection_key).where(
            models.ProductCollection.product_collection_product_key == product_key,
        )
        shares_collection = select(literal(1)).where(
            models.ProductCollection.product_collection_product_key == models.Product.product_key,
            models.ProductCollection.product_collection_collection_key.in_(collection_keys),
        ).correlate(models.Product).exists()
        matches_gender = models.Product.product_gender_key == gender_key
        matches_group = and_(matches_gender, models.Product.product_category_key == category_key)
        condition = and_(
            models.Product.product_key != product_key,
            or_(shares_collection, matches_gender),
        )
        cards = _product_cards_query(condition)
        query = (
            cards.where(cards.selected_columns.minimum_price.is_not(None))
            .order_by(None)
            .order_by(case((shares_collection, 0), (matches_group, 1), else_=2), models.Product.product_id)
            .limit(4)
        )
        return (await db.exec(query)).all()

    async def list_navigation_groups(self, db: AsyncSession):
        category_has_products = select(literal(1)).where(
            models.Product.product_category_key == models.Category.category_key,
            models.Product.product_status == "ACTIVE",
        ).exists()
        collection_has_products = select(literal(1)).select_from(models.ProductCollection).join(
            models.Product, models.Product.product_key == models.ProductCollection.product_collection_product_key,
        ).where(
            models.ProductCollection.product_collection_collection_key == models.Collection.collection_key,
            models.Product.product_status == "ACTIVE",
        ).exists()
        categories = select(
            models.Category.category_key.label("group_key"),
            models.Category.category_name.label("name"),
            literal("danh-muc").label("kind"),
        ).where(category_has_products)
        collections = select(
            models.Collection.collection_key,
            models.Collection.collection_name,
            literal("bo-suu-tap"),
        ).where(collection_has_products)
        query = union_all(categories, collections).order_by("kind", "name", "group_key")
        return (await db.exec(query)).all()

    async def find_group_name(self, db: AsyncSession, kind: CatalogGroupKind, group_key: UUID) -> str | None:
        key, name = _GROUP_COLUMNS[kind]
        return (await db.exec(select(name).where(key == group_key))).one_or_none()

    async def list_group_products(self, db: AsyncSession, kind: CatalogGroupKind, group_key: UUID):
        if kind == "danh-muc":
            condition = models.Product.product_category_key == group_key
        else:
            condition = select(literal(1)).where(
                models.ProductCollection.product_collection_product_key == models.Product.product_key,
                models.ProductCollection.product_collection_collection_key == group_key,
            ).exists()
        return (await db.exec(_product_cards_query(condition))).all()

    async def find_cart_variants(self, db: AsyncSession, variant_keys: Iterable[UUID]):
        keys = bindparam("variant_keys", list(variant_keys), type_=ARRAY(Uuid))
        sellable = and_(
            models.Variant.variant_status == "ACTIVE",
            models.Product.product_status == "ACTIVE",
            models.Variant.variant_sell_price.is_not(None),
        )
        image_url = (
            select(models.Gallery.gallery_url)
            .where(models.Gallery.gallery_product_key == models.Product.product_key)
            .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
            .limit(1)
            .correlate(models.Product)
            .scalar_subquery()
        )
        query = select(
            models.Variant.variant_key,
            models.Variant.variant_id,
            models.Variant.variant_sell_price,
            models.Variant.variant_product_key,
            models.Product.product_name,
            models.Size.size_name,
            image_url.label("image_url"),
            sellable.label("sellable"),
        ).join(
            models.Product, models.Product.product_key == models.Variant.variant_product_key,
        ).join(
            models.Size, models.Size.size_key == models.Variant.variant_size_key,
        ).where(models.Variant.variant_key == any_(keys))
        return {row.variant_key: row for row in await db.exec(query)}

    async def find_products_by_keys(self, db: AsyncSession, product_keys: Iterable[UUID]):
        key_list = list(product_keys)
        if not key_list:
            return {}
        keys = bindparam("product_keys", key_list, type_=ARRAY(Uuid))
        image_url = (
            select(models.Gallery.gallery_url)
            .where(models.Gallery.gallery_product_key == models.Product.product_key)
            .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
            .limit(1)
            .correlate(models.Product)
            .scalar_subquery()
        )
        query = select(
            models.Product.product_key,
            models.Product.product_id,
            models.Product.product_name,
            image_url.label("gallery_url"),
        ).where(models.Product.product_key == any_(keys))
        return {row.product_key: row for row in await db.exec(query)}


_INVOICE_VARIANTS = text("""
    SELECT v.variant_key, v.variant_id, p.product_name, NULL AS color_name, s.size_name
    FROM catalog.variant v
    JOIN catalog.product p ON p.product_key = v.variant_product_key
    JOIN catalog.size s ON s.size_key = v.variant_size_key
    WHERE v.variant_key IN :variant_keys
""").bindparams(bindparam("variant_keys", expanding=True))


async def find_cart_variants(db, variant_keys):
    rows = await db.execute(
        text("""
            SELECT v.variant_key, v.variant_id, p.product_name,
                   (v.variant_status = 'ACTIVE' AND p.product_status = 'ACTIVE'
                    AND v.variant_sell_price IS NOT NULL) AS sellable
            FROM catalog.variant v
            JOIN catalog.product p ON p.product_key = v.variant_product_key
            WHERE v.variant_key = ANY(:variant_keys)
        """),
        {"variant_keys": list(variant_keys)},
    )
    return {row.variant_key: row for row in rows}


async def invoice_variant_details(db, variant_keys):
    if not variant_keys:
        return {}
    result = await db.exec(_INVOICE_VARIANTS, params={"variant_keys": variant_keys})
    return {row["variant_key"]: dict(row) for row in result.mappings().all()}


async def active_product_key(db, product_id: str):
    result = await db.exec(
        text("""
            SELECT product_key FROM catalog.product
            WHERE product_id = :product_id AND product_status = 'ACTIVE'
        """),
        params={"product_id": product_id},
    )
    row = result.first()
    return row[0] if row else None


async def active_products_for_promotion(db):
    result = await db.exec(
        text("""
            SELECT product_id, product_name
            FROM catalog.product
            WHERE product_status = 'ACTIVE'
            ORDER BY product_name, product_id
        """)
    )
    return [dict(row) for row in result.mappings().all()]


async def product_ids_by_keys(db, product_keys):
    if not product_keys:
        return {}
    stmt = text(
        "SELECT product_key, product_id FROM catalog.product WHERE product_key IN :keys"
    ).bindparams(bindparam("keys", expanding=True))
    result = await db.exec(stmt, params={"keys": product_keys})
    return {row["product_key"]: row["product_id"] for row in result.mappings().all()}
