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

from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Integer, Uuid, and_, any_, bindparam, case, cast, delete, false, func, literal, or_, text, true, union_all,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog.schemas import VariantSummary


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


_SIZE_ORDER = {"XXS": 1, "XS": 2, "S": 3, "M": 4, "L": 5, "XL": 6, "2XL": 7, "XXL": 7, "3XL": 8}
_TAXONOMIES = {
    "categories": (models.Category, models.Category.category_key, models.Category.category_name),
    "collections": (models.Collection, models.Collection.collection_key, models.Collection.collection_name),
    "genders": (models.Gender, models.Gender.gender_key, models.Gender.gender_name),
    "sizes": (models.Size, models.Size.size_key, models.Size.size_name),
}
_TAXONOMY_USAGE = {
    "categories": (models.Product.product_key, models.Product.product_category_key),
    "collections": (
        models.ProductCollection.product_collection_product_key,
        models.ProductCollection.product_collection_collection_key,
    ),
    "genders": (models.Product.product_key, models.Product.product_gender_key),
    "sizes": (models.Variant.variant_product_key, models.Variant.variant_size_key),
}


def _inventory_variants_query():
    variant = models.Variant
    product = models.Product
    size = models.Size
    return (
        select(
            variant.variant_key, variant.variant_id, variant.variant_product_key,
            product.product_name, product.product_category_key.label("category_key"), size.size_name,
        )
        .join(product, product.product_key == variant.variant_product_key)
        .join(size, size.size_key == variant.variant_size_key)
    )


class CatalogRepository:
    async def get_inventory_variants(
        self, db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False,
    ) -> list[dict]:
        if not variant_keys:
            return []
        product = models.Product
        variant = models.Variant
        variants = variant.variant_key.in_(variant_keys)
        if lock:
            parents = select(variant.variant_product_key).where(variants)
            await db.exec(
                select(product.product_key).where(product.product_key.in_(parents))
                .order_by(product.product_key).with_for_update()
            )
            await db.exec(
                select(variant.variant_key).where(variants).order_by(variant.variant_key).with_for_update()
            )
        rows = await db.exec(_inventory_variants_query().where(variants).order_by(variant.variant_key))
        return [dict(row) for row in rows.mappings()]

    async def list_inventory_variants(
        self, db: AsyncSession, *, q: str = "", category_key: UUID | None = None,
        offset: int = 0, limit: int | None = 20,
    ) -> tuple[list[dict], int]:
        product = models.Product
        variant = models.Variant
        conditions = []
        if term := q.strip():
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append(product.product_name.ilike(f"%{escaped}%", escape="\\"))
        if category_key is not None:
            conditions.append(product.product_category_key == category_key)

        count = (
            select(func.count()).select_from(variant)
            .join(product, product.product_key == variant.variant_product_key)
            .where(*conditions)
        )
        page = (
            _inventory_variants_query().where(*conditions)
            .order_by(product.product_name, variant.variant_id).offset(offset).limit(limit)
        )
        total = (await db.exec(count)).one()
        rows = await db.exec(page)
        return [dict(row) for row in rows.mappings()], total

    async def inventory_categories(self, db: AsyncSession) -> list[dict]:
        category = models.Category
        rows = await db.exec(
            select(category.category_key, category.category_name).order_by(category.category_name, category.category_key)
        )
        return [dict(row) for row in rows.mappings()]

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

    async def list_taxonomy(self, db: AsyncSession, kind: str):
        _, key_column, name_column = _TAXONOMIES[kind]
        query = select(key_column, name_column).order_by(name_column, key_column)
        return [{"key": key, "name": name} for key, name in await db.exec(query)]

    async def find_taxonomy_item(self, db: AsyncSession, kind: str, item_key: UUID, *, lock: bool = False):
        model, key_column, _ = _TAXONOMIES[kind]
        query = select(model).where(key_column == item_key)
        if lock:
            query = query.with_for_update()
        return (await db.exec(query)).one_or_none()

    async def find_taxonomy_by_name(
        self, db: AsyncSession, kind: str, name: str, *, exclude_key: UUID | None = None,
    ) -> UUID | None:
        _, key_column, name_column = _TAXONOMIES[kind]
        normalized_name = func.lower(func.regexp_replace(func.trim(name_column), "[[:space:]]+", " ", "g"))
        query = select(key_column).where(normalized_name == func.lower(name))
        if exclude_key is not None:
            query = query.where(key_column != exclude_key)
        return (await db.exec(query.limit(1))).first()

    async def list_taxonomy_usage(self, db: AsyncSession, kind: str, item_key: UUID) -> list[UUID]:
        product_column, taxonomy_column = _TAXONOMY_USAGE[kind]
        return list(await db.exec(select(product_column).where(taxonomy_column == item_key)))

    async def insert_taxonomy(self, db: AsyncSession, kind: str, name: str) -> None:
        model, _, name_column = _TAXONOMIES[kind]
        db.add(model(**{name_column.key: name}))

    async def update_taxonomy(self, db: AsyncSession, kind: str, item_key: UUID, name: str) -> None:
        model, key_column, name_column = _TAXONOMIES[kind]
        await db.exec(update(model).where(key_column == item_key).values({name_column: name}))

    async def delete_taxonomy(self, db: AsyncSession, kind: str, item_key: UUID) -> None:
        model, key_column, _ = _TAXONOMIES[kind]
        await db.exec(delete(model).where(key_column == item_key))

    async def lock_scope(self, db: AsyncSession, scope: str) -> None:
        await db.exec(select(func.pg_advisory_xact_lock(func.hashtextextended(scope, 0))))

    async def find_product_by_key(
        self, db: AsyncSession, product_key: UUID, *, lock: bool = False,
    ) -> models.Product | None:
        query = select(models.Product).where(models.Product.product_key == product_key)
        if lock:
            query = query.with_for_update()
        return (await db.exec(query)).one_or_none()

    async def list_variants_by_product_key(self, db: AsyncSession, product_key: UUID):
        query = (
            select(models.Variant, models.Size.size_name)
            .join(models.Size, models.Size.size_key == models.Variant.variant_size_key)
            .where(models.Variant.variant_product_key == product_key)
            .order_by(models.Size.size_name, models.Variant.variant_id)
        )
        variants = []
        for variant, size_name in await db.exec(query):
            sell_price = variant.variant_sell_price
            variants.append({
                **variant.model_dump(),
                "size_name": size_name,
                "variant_sell_price": int(sell_price) if sell_price is not None else None,
            })
        return variants

    async def list_gallery(self, db: AsyncSession, product_key: UUID) -> list[models.Gallery]:
        query = (
            select(models.Gallery)
            .where(models.Gallery.gallery_product_key == product_key)
            .order_by(models.Gallery.gallery_order_no)
        )
        return list(await db.exec(query))

    async def list_product_collection_keys(self, db: AsyncSession, product_key: UUID) -> list[UUID]:
        query = select(models.ProductCollection.product_collection_collection_key).where(
            models.ProductCollection.product_collection_product_key == product_key,
        )
        return list(await db.exec(query))

    async def search_products(self, db: AsyncSession, filters: Mapping[str, Any], *, staff: bool = False):
        prices = (
            select(
                func.min(models.Variant.variant_sell_price).label("min_price"),
                func.max(models.Variant.variant_sell_price).label("max_price"),
            )
            .where(
                models.Variant.variant_product_key == models.Product.product_key,
                models.Variant.variant_status == "ACTIVE",
                models.Variant.variant_sell_price > 0,
            )
            .correlate(models.Product)
            .lateral("prices")
        )
        image = (
            select(models.Gallery.gallery_url)
            .where(
                models.Gallery.gallery_product_key == models.Product.product_key,
                models.Gallery.gallery_order_no == 1,
            )
            .correlate(models.Product)
            .scalar_subquery()
        )
        query = (
            select(
                models.Product, models.Category.category_name, models.Gender.gender_name,
                prices.c.min_price, prices.c.max_price, image.label("image"),
            )
            .join(models.Category, models.Category.category_key == models.Product.product_category_key)
            .join(models.Gender, models.Gender.gender_key == models.Product.product_gender_key)
            .outerjoin(prices, true())
        )
        if staff:
            if status := filters.get("status"):
                query = query.where(models.Product.product_status == status)
        else:
            query = query.where(models.Product.product_status == "ACTIVE", prices.c.min_price.is_not(None))
        if keyword := filters.get("q"):
            escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = func.unaccent(f"%{escaped}%")
            target = models.Product.product_id if staff else func.coalesce(models.Product.product_description, "")
            query = query.where(or_(
                func.unaccent(models.Product.product_name).ilike(pattern, escape="\\"),
                func.unaccent(target).ilike(pattern, escape="\\"),
            ))
        if category_key := filters.get("category_key"):
            query = query.where(models.Product.product_category_key == category_key)
        if exclude_category_key := filters.get("exclude_category_key"):
            query = query.where(models.Product.product_category_key != exclude_category_key)
        if name_patterns := filters.get("name_patterns"):
            query = query.where(or_(*(models.Product.product_name.ilike(pattern) for pattern in name_patterns)))
        if gender_key := filters.get("gender_key"):
            query = query.where(models.Product.product_gender_key == gender_key)
        if size_key := filters.get("size_key"):
            has_size = select(literal(1)).where(
                models.Variant.variant_product_key == models.Product.product_key,
                models.Variant.variant_size_key == size_key,
            ).correlate(models.Product).exists()
            query = query.where(has_size)
        if collection_key := filters.get("collection_key"):
            has_collection = select(literal(1)).where(
                models.ProductCollection.product_collection_product_key == models.Product.product_key,
                models.ProductCollection.product_collection_collection_key == collection_key,
            ).correlate(models.Product).exists()
            query = query.where(has_collection)
        normalized_name = func.lower(func.unaccent(models.Product.product_name))
        order = {
            "newest": models.Product.product_created_at.desc(),
            "price_asc": prices.c.min_price.asc(),
            "price_desc": prices.c.min_price.desc(),
            "name_asc": normalized_name.asc(),
            "name_desc": normalized_name.desc(),
        }[filters.get("sort", "newest")]
        query = query.order_by(order, models.Product.product_id.asc())
        return [
            {
                **product.model_dump(),
                "category_name": category_name,
                "gender_name": gender_name,
                "min_price": int(min_price) if min_price is not None else None,
                "max_price": int(max_price) if max_price is not None else None,
                "image": image_url,
            }
            for product, category_name, gender_name, min_price, max_price, image_url in await db.exec(query)
        ]

    async def find_product_by_name(
        self, db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
    ) -> UUID | None:
        query = select(models.Product.product_key).where(
            func.lower(func.trim(models.Product.product_name)) == func.lower(name),
        )
        if exclude_key is not None:
            query = query.where(models.Product.product_key != exclude_key)
        return (await db.exec(query.limit(1))).first()

    async def next_product_code(self, db: AsyncSession) -> int:
        await self.lock_scope(db, "catalog.product.code")
        suffix = cast(func.substr(models.Product.product_id, 4), Integer)
        return (await db.exec(select(func.coalesce(func.max(suffix), 0) + 1))).one()

    async def insert_product(self, db: AsyncSession, product: models.Product) -> UUID:
        db.add(product)
        await db.flush()
        assert product.product_key is not None
        return product.product_key

    async def update_product(self, db: AsyncSession, product: models.Product) -> None:
        product.sqlmodel_update({"product_updated_at": func.now()})
        await db.flush()

    async def replace_collections(
        self, db: AsyncSession, product_key: UUID, collection_keys: Iterable[UUID],
    ) -> None:
        await db.exec(delete(models.ProductCollection).where(
            models.ProductCollection.product_collection_product_key == product_key,
        ))
        db.add_all([
            models.ProductCollection(
                product_collection_product_key=product_key,
                product_collection_collection_key=collection_key,
            )
            for collection_key in sorted(set(collection_keys))
        ])

    async def replace_gallery(
        self, db: AsyncSession, product_key: UUID, rows: Iterable[tuple[UUID | None, int, str]],
    ) -> None:
        await db.exec(delete(models.Gallery).where(models.Gallery.gallery_product_key == product_key))
        db.add_all([
            models.Gallery(gallery_key=gallery_key, gallery_product_key=product_key, gallery_order_no=order_no, gallery_url=url)
            for gallery_key, order_no, url in rows
        ])

    async def lock_references(
        self, db: AsyncSession, category_key: UUID, gender_key: UUID, collection_keys: Iterable[UUID],
    ) -> bool:
        for kind, keys in (
            ("categories", (category_key,)),
            ("collections", sorted(set(collection_keys))),
            ("genders", (gender_key,)),
        ):
            _, key_column, _ = _TAXONOMIES[kind]
            for item_key in keys:
                query = select(key_column).where(key_column == item_key).with_for_update(read=True, key_share=True)
                if (await db.exec(query)).one_or_none() is None:
                    return False
        return True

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

    async def get_variants(
        self, db: AsyncSession, variant_keys: set[UUID]
    ) -> dict[UUID, VariantSummary]:
        statement = (
            select(
                models.Variant.variant_key,
                models.Variant.variant_id,
                models.Product.product_id,
                models.Product.product_name,
                models.Variant.variant_sell_price,
            )
            .select_from(models.Variant)
            .join(models.Product, models.Variant.variant_product_key == models.Product.product_key)
            .where(models.Variant.variant_key.in_(tuple(variant_keys)))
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
        self, db: AsyncSession, product_codes: set[str]
    ) -> dict[str, str]:
        statement = (
            select(models.Product.product_id, models.Gallery.gallery_url)
            .select_from(models.Product)
            .join(models.Gallery, models.Gallery.gallery_product_key == models.Product.product_key)
            .where(models.Product.product_id.in_(product_codes), models.Gallery.gallery_order_no == 1)
        )
        return {code: url for code, url in await db.exec(statement)}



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
