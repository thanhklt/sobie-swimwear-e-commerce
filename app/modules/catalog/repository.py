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

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import (
    Integer, Uuid, and_, any_, bindparam, case, cast, delete, func, literal, or_, text, true, union_all,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by, insert
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog._hard_code_value import SIZES_BY_TYPE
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


_SIZE_ORDER = {
    name: rank
    for rank, name in enumerate(name for sizes in SIZES_BY_TYPE.values() for name in sizes)
}


def _variant_size_order():
    name = models.Size.size_name
    rank = case(_SIZE_ORDER, value=name, else_=len(_SIZE_ORDER))
    return rank, func.length(name), name, models.Variant.variant_id


_TAXONOMIES = {
    "categories": (models.Category, models.Category.category_key, models.Category.category_name),
    "collections": (models.Collection, models.Collection.collection_key, models.Collection.collection_name),
    "genders": (models.Gender, models.Gender.gender_key, models.Gender.gender_name),
    "sizes": (models.Size, models.Size.size_key, models.Size.size_name),
}
_COLLECTION_MEMBERSHIP = (
    models.ProductCollection, models.ProductCollection.product_collection_product_key,
    models.ProductCollection.product_collection_collection_key,
)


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


def _normalized_taxonomy_name(name):
    return func.lower(func.regexp_replace(func.trim(name), "[[:space:]]+", " ", "g"))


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


def _inventory_variants_query():
    variant = models.Variant
    product = models.Product
    size = models.Size
    return (
        select(
            variant.variant_key, variant.variant_id, variant.variant_product_key,
            product.product_name, size.size_name,
            variant.variant_quantity.label("quantity"),
        )
        .join(product, product.product_key == variant.variant_product_key)
        .join(size, size.size_key == variant.variant_size_key)
    )


class CatalogRepository:
    async def read_variants_product_ids(
        self, db: AsyncSession, variant_keys: Iterable[UUID],
    ) -> dict[UUID, str]:
        keys = list(variant_keys)
        if not keys:
            return {}
        query = (
            select(models.Variant.variant_key, models.Product.product_id)
            .join(models.Product, models.Product.product_key == models.Variant.variant_product_key)
            .where(models.Variant.variant_key.in_(keys))
        )
        return dict((await db.exec(query)).all())

    async def read_products_for_home(
        self,
        db: AsyncSession,
        limit: int,
        *,
        product_ids: list[str] | None = None,
    ):
        product = models.Product
        variant = models.Variant
        gallery = models.Gallery
        variants = (
            select(
                func.min(variant.variant_sell_price).label("min_price"),
                func.max(variant.variant_sell_price).label("max_price"),
                func.array_agg(variant.variant_key).label("variant_keys"),
            )
            .where(
                variant.variant_product_key == product.product_key,
                variant.variant_sell_price > 0,
            )
            .correlate(product)
            .lateral("home_variants")
        )
        image = (
            select(gallery.gallery_url)
            .where(gallery.gallery_product_key == product.product_key, gallery.gallery_order_no == 1)
            .correlate(product)
            .scalar_subquery()
        )
        query = (
            select(
                product.product_key, product.product_id, product.product_name,
                variants.c.min_price, variants.c.max_price, variants.c.variant_keys, image.label("image_url"),
            )
            .join(variants, true())
            .where(product.product_status == "ACTIVE", variants.c.min_price.is_not(None))
        )
        if product_ids is None:
            query = query.order_by(product.product_created_at.desc(), product.product_id)
        elif not product_ids:
            return []
        else:
            rank = {product_id: index for index, product_id in enumerate(product_ids)}
            query = query.where(product.product_id.in_(product_ids)).order_by(case(rank, value=product.product_id))
        return (await db.exec(query.limit(limit))).all()

    async def read_products_for_storefront(self, db: AsyncSession):
        product, variant, gallery = models.Product, models.Variant, models.Gallery
        sellable = variant.variant_sell_price > 0
        size_order = _variant_size_order()
        variants = (
            select(
                func.min(variant.variant_sell_price).filter(sellable).label("min_price"),
                func.max(variant.variant_sell_price).filter(sellable).label("max_price"),
                func.array_agg(aggregate_order_by(variant.variant_key, *size_order))
                .filter(sellable).label("variant_keys"),
                func.array_agg(aggregate_order_by(models.Size.size_name, *size_order))
                .filter(sellable).label("variant_size_names"),
                func.array_agg(variant.variant_size_key.distinct()).label("size_keys"),
                func.array_agg(variant.variant_size_key.distinct()).filter(sellable).label("sellable_size_keys"),
            )
            .join(models.Size, models.Size.size_key == variant.variant_size_key)
            .where(variant.variant_product_key == product.product_key)
            .correlate(product)
            .lateral("storefront_variants")
        )
        image = (
            select(gallery.gallery_url)
            .where(gallery.gallery_product_key == product.product_key, gallery.gallery_order_no == 1)
            .correlate(product)
            .scalar_subquery()
        )
        query = (
            select(
                product.product_key, product.product_id, product.product_name,
                product.product_description, product.product_created_at,
                product.product_gender_key, models.Gender.gender_name,
                variants.c.min_price, variants.c.max_price, variants.c.variant_keys, variants.c.size_keys,
                variants.c.sellable_size_keys, variants.c.variant_size_names, image.label("image"),
            )
            .join(models.Gender, models.Gender.gender_key == product.product_gender_key)
            .join(variants, true())
            .where(product.product_status == "ACTIVE", variants.c.min_price.is_not(None))
        )
        return (await db.exec(query)).all()

    async def read_products_taxonomies(self, db: AsyncSession, kind: str, product_keys: Iterable[UUID]):
        taxon, key, name = _TAXONOMIES[kind]
        if kind == "categories":
            product_column = models.Product.product_key
            taxonomy_column = models.Product.product_category_key
        else:
            _, product_column, taxonomy_column = _COLLECTION_MEMBERSHIP
        query = (
            select(product_column, key, name)
            .join(taxon, key == taxonomy_column)
            .where(product_column.in_(list(product_keys)))
            .order_by(name, key)
        )
        by_product = defaultdict(list)
        for product_key, taxon_key, taxon_name in await db.exec(query):
            by_product[product_key].append({"key": taxon_key, "name": taxon_name})
        return by_product

    async def read_variants_for_inventory(
        self, db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False,
    ) -> list[dict]:
        if not variant_keys:
            return []
        variant = models.Variant
        variants = variant.variant_key.in_(variant_keys)
        if lock:
            await read_variants_stock_for_update(db, variant_keys, mode="update")
        rows = await db.exec(_inventory_variants_query().where(variants).order_by(variant.variant_key))
        return [dict(row) for row in rows.mappings()]

    async def read_variants_for_inventory_page(
        self, db: AsyncSession, *, q: str = "", category_key: UUID | None = None,
        offset: int = 0, limit: int | None = 20, sort: str = "name_asc", max_quantity: int | None = None,
    ) -> tuple[list[dict], int]:
        product = models.Product
        variant = models.Variant
        conditions = []
        if term := q.strip():
            pattern = f"%{_escape_like(term)}%"
            name_pattern = rf"(^|[^[:alnum:]_]){re.escape(term)}($|[^[:alnum:]_])"
            conditions.append(or_(
                func.unaccent(product.product_name).op("~*")(func.unaccent(name_pattern)),
                product.product_id.ilike(pattern, escape="\\"),
            ))
        if category_key is not None:
            conditions.append(models.Product.product_category_key == category_key)
        if max_quantity is not None:
            conditions.append(variant.variant_quantity <= max_quantity)

        ordering = {
            "name_asc": (product.product_name, variant.variant_id),
            "name_desc": (product.product_name.desc(), variant.variant_id),
            "quantity_desc": (variant.variant_quantity.desc(), product.product_name, variant.variant_id),
            "quantity_asc": (variant.variant_quantity, product.product_name, variant.variant_id),
        }[sort]
        count = (
            select(func.count()).select_from(variant)
            .join(product, product.product_key == variant.variant_product_key)
            .where(*conditions)
        )
        page = (
            _inventory_variants_query().where(*conditions)
            .order_by(*ordering).offset(offset).limit(limit)
        )
        total = (await db.exec(count)).one()
        rows = await db.exec(page)
        return [dict(row) for row in rows.mappings()], total

    async def read_categories_for_inventory(self, db: AsyncSession) -> list[dict]:
        category = models.Category
        rows = await db.exec(
            select(category.category_key, category.category_name).order_by(category.category_name, category.category_key)
        )
        return [dict(row) for row in rows.mappings()]

    async def read_a_product(self, db: AsyncSession, product_id: str):
        query = select(
            models.Product.product_key,
            models.Product.product_id,
            models.Product.product_name,
            models.Product.product_description,
            models.Product.product_gender_key,
            models.Product.product_category_key,
            models.Category.category_name,
            models.Gender.gender_name,
        ).join(
            models.Gender, models.Gender.gender_key == models.Product.product_gender_key,
        ).join(
            models.Category, models.Category.category_key == models.Product.product_category_key,
        ).where(models.Product.product_id == product_id, models.Product.product_status == "ACTIVE")
        return (await db.exec(query)).one_or_none()

    async def read_a_product_key(self, db: AsyncSession, product_id: str, *, include_inactive: bool) -> UUID | None:
        query = select(models.Product.product_key).where(models.Product.product_id == product_id)
        if not include_inactive:
            query = query.where(models.Product.product_status == "ACTIVE")
        return (await db.exec(query.with_for_update(read=True))).one_or_none()

    async def read_galleries_for_product(self, db: AsyncSession, product_key: UUID) -> tuple[str, ...]:
        query = (
            select(models.Gallery.gallery_url)
            .where(models.Gallery.gallery_product_key == product_key)
            .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
        )
        return tuple(await db.exec(query))

    async def read_variants_for_product(self, db: AsyncSession, product_key: UUID):
        query = select(
            models.Variant.variant_key,
            models.Variant.variant_sell_price,
            models.Size.size_name,
        ).join(
            models.Size, models.Size.size_key == models.Variant.variant_size_key,
        ).where(models.Variant.variant_product_key == product_key).order_by(
            *_variant_size_order(),
        )
        return (await db.exec(query)).all()

    async def read_products_related(
        self, db: AsyncSession, product_key: UUID, *, gender_key: UUID, category_key: UUID,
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

    async def read_taxonomies_for_navigation(self, db: AsyncSession):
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
        )
        collections = select(
            models.Collection.collection_key,
            models.Collection.collection_name,
            literal("bo-suu-tap"),
        ).where(collection_has_products)
        query = union_all(categories, collections).order_by("kind", "name", "group_key")
        return (await db.exec(query)).all()

    async def read_variants_for_cart(self, db: AsyncSession, variant_keys: Iterable[UUID]):
        keys = bindparam("variant_keys", list(variant_keys), type_=ARRAY(Uuid))
        sellable = and_(
            models.Product.product_status == "ACTIVE",
            models.Variant.variant_sell_price > 0,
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

    async def read_taxonomies(self, db: AsyncSession, kind: str, q: str = ""):
        _, key_column, name_column = _TAXONOMIES[kind]
        query = select(key_column.label("key"), name_column.label("name")).order_by(name_column, key_column)
        if kind == "categories":
            query = query.add_columns(models.Category.category_size_type.label("size_type"))
        elif kind == "sizes":
            query = query.order_by(None).order_by(
                case(_SIZE_ORDER, value=name_column, else_=len(_SIZE_ORDER)), name_column, key_column,
            )
        if q:
            escaped = _escape_like(q)
            query = query.where(_normalized_taxonomy_name(name_column).ilike(f"%{escaped}%", escape="\\"))
        return [dict(row) for row in (await db.exec(query)).mappings()]

    async def read_collections_for_staff(self, db: AsyncSession):
        collection = models.Collection
        query = select(
            collection.collection_key, collection.collection_name,
            collection.collection_banner_image_url, collection.collection_banner_description,
            collection.collection_home_order_no,
        ).order_by(collection.collection_name, collection.collection_key)
        return [
            {"key": key, "name": name, "banner_image": image, "banner_description": description,
             "home_order_no": home_order_no}
            for key, name, image, description, home_order_no in await db.exec(query)
        ]

    async def read_collections_for_update(self, db: AsyncSession, keys: list[UUID]) -> list[models.Collection]:
        collection = models.Collection
        query = (
            select(collection)
            .where(or_(collection.collection_home_order_no.is_not(None), collection.collection_key.in_(keys)))
            .order_by(collection.collection_key)
            .with_for_update()
        )
        return list(await db.exec(query))

    async def update_collections_home_order(
        self, db: AsyncSession, locked: list[models.Collection], ordered: list[models.Collection],
    ) -> None:
        for item in locked:
            item.collection_home_order_no = None
        await db.flush()
        for position, item in enumerate(ordered, 1):
            item.collection_home_order_no = position

    async def read_a_collection_banner_exists(self, db: AsyncSession, image_url: str) -> bool:
        collection = models.Collection
        query = select(collection.collection_key).where(collection.collection_banner_image_url == image_url)
        return (await db.exec(query.limit(1))).first() is not None

    async def read_taxonomies_by_names(self, db: AsyncSession, kind: str, names: list[str]):
        _, key_column, name_column = _TAXONOMIES[kind]
        query = (
            select(key_column, name_column)
            .where(_normalized_taxonomy_name(name_column).in_(
                [_normalized_taxonomy_name(name) for name in names]
            ))
            .order_by(name_column, key_column)
        )
        return [{"key": key, "name": name} for key, name in await db.exec(query)]

    async def read_a_taxonomy(self, db: AsyncSession, kind: str, item_key: UUID, *, lock: bool = False, key_share: bool = False):
        model, key_column, _ = _TAXONOMIES[kind]
        query = select(model).where(key_column == item_key)
        if key_share:
            query = query.with_for_update(read=True, key_share=True)
        elif lock:
            query = query.with_for_update()
        return (await db.exec(query)).one_or_none()

    async def read_a_taxonomy_by_name(
        self, db: AsyncSession, kind: str, name: str, *, exclude_key: UUID | None = None,
    ) -> UUID | None:
        _, key_column, name_column = _TAXONOMIES[kind]
        normalized_name = _normalized_taxonomy_name(name_column)
        query = select(key_column).where(normalized_name == func.lower(name))
        if exclude_key is not None:
            query = query.where(key_column != exclude_key)
        return (await db.exec(query.limit(1))).first()

    async def read_product_counts_by_taxonomy(self, db: AsyncSession, kind: str) -> dict[UUID, int]:
        taxon_column = (
            models.Product.product_category_key if kind == "categories" else _COLLECTION_MEMBERSHIP[2]
        )
        return dict((await db.exec(select(taxon_column, func.count()).group_by(taxon_column))).all())

    async def read_products_by_taxonomy(
        self, db: AsyncSession, kind: str, item_key: UUID, *, q: str, candidates: bool = False,
        category_key: UUID | None = None, page: int = 1, limit: int = 20,
        status: str | None = None, size_type: str | None = None,
    ) -> tuple[list[dict], int]:
        product, gallery = models.Product, models.Gallery
        if kind == "categories":
            linked = product.product_category_key == item_key
        else:
            _, product_column, taxon_column = _COLLECTION_MEMBERSHIP
            linked = select(literal(1)).where(
                product_column == product.product_key, taxon_column == item_key,
            ).correlate(product).exists()
        conditions = [~linked if candidates else linked]
        if q:
            conditions.append(_product_keyword(q, staff=True))
        if category_key is not None:
            conditions.append(models.Product.product_category_key == category_key)
        if status is not None:
            conditions.append(product.product_status == status)
        total = 0 if candidates else (
            await db.exec(select(func.count()).select_from(product).where(*conditions))
        ).one()
        offset = min(page - 1, (max(total, 1) - 1) // limit) * limit
        query = select(
            product.product_key, product.product_id, product.product_name, product.product_status,
        ).where(*conditions).order_by(product.product_name, product.product_id).offset(offset).limit(limit)
        if not candidates:
            prices = _product_sell_prices()
            query = query.add_columns(
                prices.c.min_price.label("product_display_price"), prices.c.max_price.label("product_max_price"),
            ).outerjoin(prices, true())
            rows = [dict(row) for row in (await db.exec(query)).mappings()]
            for row in rows:
                for field in ("product_display_price", "product_max_price"):
                    if row[field] is not None:
                        row[field] = int(row[field])
            return rows, total
        image = (
            select(gallery.gallery_url)
            .where(gallery.gallery_product_key == product.product_key)
            .order_by(gallery.gallery_order_no, gallery.gallery_key)
            .limit(1)
            .correlate(product)
            .scalar_subquery()
        )
        query = query.join(
            models.Category, models.Category.category_key == product.product_category_key,
        ).add_columns(image.label("image"), models.Category.category_name)
        if size_type is not None:
            query = query.where(models.Category.category_size_type == size_type)
        return [dict(row) for row in (await db.exec(query)).mappings()], total

    async def read_a_product_count_by_keys(self, db: AsyncSession, keys: list[UUID]) -> int:
        product_key = models.Product.product_key
        return (await db.exec(select(func.count()).where(product_key.in_(keys)))).one()

    async def create_product_collections(self, db: AsyncSession, item_key: UUID, keys: list[UUID]) -> int:
        model, product_column, taxon_column = _COLLECTION_MEMBERSHIP
        query = (
            insert(model)
            .values([{product_column.key: key, taxon_column.key: item_key} for key in keys])
            .on_conflict_do_nothing(index_elements=[product_column, taxon_column])
            .returning(product_column)
        )
        return len((await db.exec(query)).all())

    async def delete_product_collections(self, db: AsyncSession, item_key: UUID, keys: list[UUID]) -> int:
        model, product_column, taxon_column = _COLLECTION_MEMBERSHIP
        query = delete(model).where(taxon_column == item_key, product_column.in_(keys)).returning(product_column)
        return len((await db.exec(query)).all())

    async def create_a_category(self, db: AsyncSession, name: str, size_type: str) -> UUID:
        item = models.Category(category_name=name, category_size_type=size_type)
        db.add(item)
        await db.flush()
        assert item.category_key is not None
        return item.category_key

    async def update_a_category(
        self, db: AsyncSession, item: models.Category, name: str, size_type: str,
    ) -> None:
        item.sqlmodel_update({"category_name": name, "category_size_type": size_type})
        db.add(item)

    async def read_sizes_by_name(self, db: AsyncSession, names: tuple[str, ...]) -> dict[UUID, str]:
        size = models.Size
        query = select(size.size_key, size.size_name).where(size.size_name.in_(names))
        return dict((await db.exec(query)).all())

    async def read_categories_size_types(self, db: AsyncSession, keys: list[UUID]) -> set[str]:
        category, product = models.Category, models.Product
        query = (
            select(category.category_size_type)
            .join(product, product.product_category_key == category.category_key)
            .where(product.product_key.in_(keys))
            .distinct()
        )
        return set(await db.exec(query))

    async def read_sizes_for_variants(
        self, db: AsyncSession, *, product_keys: list[UUID] | None = None, category_key: UUID | None = None,
    ) -> set[str]:
        variant, size = models.Variant, models.Size
        query = select(size.size_name).join(variant, variant.variant_size_key == size.size_key)
        if category_key is not None:
            product = models.Product
            query = query.join(product, product.product_key == variant.variant_product_key).where(
                product.product_category_key == category_key,
            )
        if product_keys is not None:
            query = query.where(variant.variant_product_key.in_(product_keys))
        return set(await db.exec(query.distinct()))

    async def update_products_category(self, db: AsyncSession, category_key: UUID, keys: list[UUID]) -> int:
        product = models.Product
        query = (
            update(product)
            .where(product.product_key.in_(keys), product.product_category_key != category_key)
            .values(product_category_key=category_key, product_updated_at=func.now())
            .returning(product.product_key)
        )
        return len((await db.exec(query)).all())

    async def create_a_collection(
        self, db: AsyncSession, name: str, image_url: str | None, description: str | None,
    ) -> UUID:
        item = models.Collection(
            collection_name=name,
            collection_banner_image_url=image_url,
            collection_banner_description=description,
        )
        db.add(item)
        await db.flush()
        assert item.collection_key is not None
        return item.collection_key

    async def update_a_collection(
        self, db: AsyncSession, collection: models.Collection,
        name: str, image_url: str | None, description: str | None,
    ) -> None:
        collection.collection_name = name
        collection.collection_banner_image_url = image_url
        collection.collection_banner_description = description
        db.add(collection)

    async def delete_a_taxonomy(self, db: AsyncSession, kind: str, item_key: UUID) -> None:
        model, key_column, _ = _TAXONOMIES[kind]
        await db.exec(delete(model).where(key_column == item_key))

    async def create_a_catalog_lock(self, db: AsyncSession, scope: str) -> None:
        await db.exec(select(func.pg_advisory_xact_lock(func.hashtextextended(scope, 0))))

    async def read_a_product_by_key(
        self, db: AsyncSession, product_key: UUID, *, lock: bool = False,
    ) -> models.Product | None:
        query = select(models.Product).where(models.Product.product_key == product_key)
        if lock:
            query = query.with_for_update()
        return (await db.exec(query)).one_or_none()

    async def read_variants_by_product_key(self, db: AsyncSession, product_key: UUID):
        query = (
            select(models.Variant, models.Size.size_name)
            .join(models.Size, models.Size.size_key == models.Variant.variant_size_key)
            .where(models.Variant.variant_product_key == product_key)
            .order_by(*_variant_size_order())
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

    async def update_variants_prices(self, db: AsyncSession, prices: Mapping[UUID, int]) -> None:
        for key, price in sorted(prices.items()):
            await db.exec(
                update(models.Variant).where(models.Variant.variant_key == key).values(variant_sell_price=price),
            )

    async def read_variants_existing_ids(self, db: AsyncSession, variant_ids: Iterable[str]) -> set[str]:
        variant = models.Variant
        query = select(variant.variant_id).where(variant.variant_id.in_(variant_ids))
        return set(await db.exec(query))

    async def create_variants(self, db: AsyncSession, variants: list[models.Variant]) -> None:
        db.add_all(variants)

    async def read_galleries(self, db: AsyncSession, product_key: UUID) -> list[models.Gallery]:
        query = (
            select(models.Gallery)
            .where(models.Gallery.gallery_product_key == product_key)
            .order_by(models.Gallery.gallery_order_no)
        )
        return list(await db.exec(query))

    async def read_products_for_staff(self, db: AsyncSession, q: str, limit: int) -> tuple[list[dict], int]:
        product, gallery = models.Product, models.Gallery
        condition = _product_keyword(q, staff=True)
        image = (
            select(gallery.gallery_url)
            .where(gallery.gallery_product_key == product.product_key, gallery.gallery_order_no == 1)
            .correlate(product).scalar_subquery()
        )
        query = (
            select(product.product_key, product.product_id, product.product_name,
                   product.product_status, image.label("image"))
            .where(condition)
            .order_by(product.product_created_at.desc(), product.product_id)
            .limit(limit)
        )
        rows = (await db.exec(query)).mappings().all()
        total = (await db.exec(select(func.count()).select_from(product).where(condition))).one()
        return [dict(row) for row in rows], total

    async def read_products(self, db: AsyncSession, filters: Mapping[str, Any], *, staff: bool = False):
        prices = _product_sell_prices()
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
                models.Product, models.Gender.gender_name,
                prices.c.min_price, prices.c.max_price, image.label("image"),
            )
            .join(models.Gender, models.Gender.gender_key == models.Product.product_gender_key)
            .outerjoin(prices, true())
        )
        if staff:
            if status := filters.get("status"):
                query = query.where(models.Product.product_status == status)
        else:
            query = query.where(models.Product.product_status == "ACTIVE", prices.c.min_price.is_not(None))
        if "product_ids" in filters:
            query = query.where(models.Product.product_id.in_(filters["product_ids"]))
        if keyword := filters.get("q"):
            query = query.where(_product_keyword(keyword, staff=staff))
        if category_key := filters.get("category_key"):
            query = query.where(models.Product.product_category_key == category_key)
        if category_keys := filters.get("category_keys"):
            query = query.where(models.Product.product_category_key.in_(category_keys))
        if gender_key := filters.get("gender_key"):
            query = query.where(models.Product.product_gender_key == gender_key)
        if size_key := filters.get("size_key"):
            has_size = select(literal(1)).where(
                models.Variant.variant_product_key == models.Product.product_key,
                models.Variant.variant_size_key == size_key,
            ).correlate(models.Product).exists()
            query = query.where(has_size)
        if collection_keys := filters.get("collection_keys"):
            has_collection = select(literal(1)).where(
                models.ProductCollection.product_collection_product_key == models.Product.product_key,
                models.ProductCollection.product_collection_collection_key.in_(collection_keys),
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
        rows = list(await db.exec(query))
        categories = (
            await self.read_products_taxonomies(db, "categories", [row[0].product_key for row in rows]) if staff and rows else {}
        )
        return [
            {
                **product.model_dump(),
                "categories": categories.get(product.product_key, []),
                "gender_name": gender_name,
                "min_price": int(min_price) if min_price is not None else None,
                "max_price": int(max_price) if max_price is not None else None,
                "image": image_url,
            }
            for product, gender_name, min_price, max_price, image_url in rows
        ]

    async def read_a_product_by_name(
        self, db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
    ) -> UUID | None:
        query = select(models.Product.product_key).where(
            func.lower(func.trim(models.Product.product_name)) == func.lower(name),
        )
        if exclude_key is not None:
            query = query.where(models.Product.product_key != exclude_key)
        return (await db.exec(query.limit(1))).first()

    async def read_a_product_next_code(self, db: AsyncSession) -> int:
        await self.create_a_catalog_lock(db, "catalog.product.code")
        suffix = cast(func.substr(models.Product.product_id, 4), Integer)
        return (await db.exec(select(func.coalesce(func.max(suffix), 0) + 1))).one()

    async def create_a_product(self, db: AsyncSession, product: models.Product) -> UUID:
        db.add(product)
        await db.flush()
        assert product.product_key is not None
        return product.product_key

    async def update_a_product(self, db: AsyncSession, product: models.Product) -> None:
        product.sqlmodel_update({"product_updated_at": func.now()})
        await db.flush()

    async def update_galleries(
        self, db: AsyncSession, product_key: UUID, rows: Iterable[tuple[UUID | None, int, str]],
    ) -> None:
        await db.exec(delete(models.Gallery).where(models.Gallery.gallery_product_key == product_key))
        db.add_all([
            models.Gallery(gallery_key=gallery_key, gallery_product_key=product_key, gallery_order_no=order_no, gallery_url=url)
            for gallery_key, order_no, url in rows
        ])

    async def read_galleries_referenced_urls(self, db: AsyncSession, urls: Iterable[str]) -> set[str]:
        query = select(models.Gallery.gallery_url).where(models.Gallery.gallery_url.in_(list(urls)))
        return set(await db.exec(query))

    async def read_variants_keys_by_product_name(self, db: AsyncSession, q: str) -> list[UUID]:
        product, variant = models.Product, models.Variant
        query = (
            select(variant.variant_key)
            .join(product, variant.variant_product_key == product.product_key)
            .where(product.product_name.icontains(q, autoescape=True))
        )
        return list((await db.exec(query)).all())

    async def read_products_by_keys(self, db: AsyncSession, product_keys: Iterable[UUID]):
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
            models.Product.product_status,
        ).where(models.Product.product_key == any_(keys))
        return {row.product_key: row for row in await db.exec(query)}

    async def read_variants_prices_for_products(
        self, db: AsyncSession, product_keys: Iterable[UUID],
    ) -> dict[UUID, list[dict[str, Any]]]:
        key_list = list(product_keys)
        if not key_list:
            return {}
        query = (
            select(
                models.Variant.variant_product_key,
                models.Size.size_name,
                models.Variant.variant_sell_price,
            )
            .join(models.Size, models.Size.size_key == models.Variant.variant_size_key)
            .where(
                models.Variant.variant_product_key.in_(key_list),
                models.Variant.variant_sell_price.is_not(None),
            )
            .order_by(*_variant_size_order())
        )
        grouped: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
        for product_key, size_name, sell_price in await db.exec(query):
            grouped[product_key].append({"size": size_name, "price": int(sell_price)})
        return dict(grouped)

    async def read_variants_for_wishlist(self, db: AsyncSession, product_keys: Iterable[UUID]):
        query = select(
            models.Variant.variant_product_key, models.Variant.variant_key, models.Variant.variant_sell_price,
        ).where(
            models.Variant.variant_product_key.in_(list(product_keys)),
        )
        return (await db.exec(query)).all()

    async def read_variants(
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

    async def read_products_thumbnails(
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
    SELECT v.variant_key, v.variant_id, p.product_id, p.product_name, NULL AS color_name, s.size_name,
           (
             SELECT g.gallery_url
             FROM catalog.gallery g
             WHERE g.gallery_product_key = p.product_key
             ORDER BY g.gallery_order_no, g.gallery_key
             LIMIT 1
           ) AS image_url
    FROM catalog.variant v
    JOIN catalog.product p ON p.product_key = v.variant_product_key
    JOIN catalog.size s ON s.size_key = v.variant_size_key
    WHERE v.variant_key IN :variant_keys
""").bindparams(bindparam("variant_keys", expanding=True))


async def read_variants_for_cart(db, variant_keys):
    rows = await db.execute(
        text("""
            SELECT v.variant_key, v.variant_id, p.product_name,
                   (p.product_status = 'ACTIVE' AND v.variant_sell_price > 0) AS sellable
            FROM catalog.variant v
            JOIN catalog.product p ON p.product_key = v.variant_product_key
            WHERE v.variant_key = ANY(:variant_keys)
        """),
        {"variant_keys": list(variant_keys)},
    )
    return {row.variant_key: row for row in rows}


async def read_variants_for_invoice(db, variant_keys):
    if not variant_keys:
        return {}
    result = await db.exec(_INVOICE_VARIANTS, params={"variant_keys": variant_keys})
    return {row["variant_key"]: dict(row) for row in result.mappings().all()}


async def read_variants_stock(db: AsyncSession, variant_keys: Iterable[UUID]) -> dict[UUID, int]:
    keys = list(variant_keys)
    if not keys:
        return {}
    variant = models.Variant
    query = select(variant.variant_key, variant.variant_quantity).where(variant.variant_key.in_(keys))
    return dict((await db.exec(query)).all())


async def read_variants_stock_for_update(
    db: AsyncSession, variant_keys: Iterable[UUID], *, mode: Literal["share", "update"],
) -> dict[UUID, dict]:
    keys = list(variant_keys)
    if not keys:
        return {}
    variant = models.Variant
    matches = variant.variant_key.in_(keys)
    if mode == "update":
        product = models.Product
        parents = select(variant.variant_product_key).where(matches)
        await db.exec(
            select(product.product_key).where(product.product_key.in_(parents))
            .order_by(product.product_key).with_for_update()
        )
    query = (
        select(variant.variant_key, variant.variant_quantity, variant.variant_cost_price)
        .where(matches)
        .order_by(variant.variant_key)
        .with_for_update(read=mode == "share")
    )
    return {
        key: {"quantity": quantity, "cost_price": cost_price}
        for key, quantity, cost_price in await db.exec(query)
    }


async def update_a_variant_deduct_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> None:
    variant = models.Variant
    query = (
        update(variant)
        .where(variant.variant_key == variant_key, variant.variant_quantity >= quantity)
        .values(variant_quantity=variant.variant_quantity - quantity)
        .returning(variant.variant_key)
    )
    if (await db.exec(query)).first() is None:
        raise ValueError("Không đủ tồn kho để trừ.")


async def update_a_variant_restore_stock(db: AsyncSession, variant_key: UUID, quantity: int) -> bool:
    variant = models.Variant
    query = (
        update(variant)
        .where(variant.variant_key == variant_key)
        .values(variant_quantity=variant.variant_quantity + quantity)
        .returning(variant.variant_quantity)
    )
    row = (await db.exec(query)).first()
    if row is None:
        raise ValueError("Không tìm thấy biến thể cần hoàn tồn kho.")
    return row[0] == quantity > 0


async def read_a_variant_cost_price(db: AsyncSession, variant_key: UUID) -> Decimal:
    variant = models.Variant
    query = select(variant.variant_cost_price).where(variant.variant_key == variant_key)
    cost_price = (await db.exec(query)).one_or_none()
    return cost_price if cost_price is not None else Decimal("0")


async def update_a_variant_stock(
    db: AsyncSession, variant_key: UUID, *, quantity: int, cost_price: int | Decimal,
) -> None:
    variant = models.Variant
    await db.exec(
        update(variant).where(variant.variant_key == variant_key)
        .values(variant_quantity=quantity, variant_cost_price=cost_price)
    )


async def read_a_product_active_key(db, product_id: str):
    result = await db.exec(
        text("""
            SELECT product_key FROM catalog.product
            WHERE product_id = :product_id AND product_status = 'ACTIVE'
        """),
        params={"product_id": product_id},
    )
    row = result.first()
    return row[0] if row else None


async def read_products_for_promotion(db):
    cover = (
        select(models.Gallery.gallery_url)
        .where(models.Gallery.gallery_product_key == models.Product.product_key)
        .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
        .limit(1)
        .scalar_subquery()
    )
    products_stmt = (
        select(
            models.Product.product_key,
            models.Product.product_id,
            models.Product.product_name,
            models.Category.category_name,
            cover,
        )
        .outerjoin(models.Category, models.Category.category_key == models.Product.product_category_key)
        .where(models.Product.product_status == "ACTIVE")
        .order_by(models.Product.product_name, models.Product.product_id)
    )
    rows = (await db.exec(products_stmt)).all()
    if not rows:
        return []
    prices_by_key = await CatalogRepository().read_variants_prices_for_products(
        db, [row[0] for row in rows],
    )
    membership = models.ProductCollection
    collections = select(
        membership.product_collection_product_key, models.Collection.collection_name,
    ).join(models.Collection, models.Collection.collection_key == membership.product_collection_collection_key)
    names = {}
    for key, name in await db.exec(collections):
        names.setdefault(key, []).append(name)
    items = []
    for product_key, product_id, product_name, category, image_url in rows:
        size_prices = prices_by_key.get(product_key, [])
        prices = [item["price"] for item in size_prices]
        items.append({
            "product_id": product_id,
            "product_name": product_name,
            "category": category or "",
            "collections": names.get(product_key, []),
            "image_url": image_url,
            "min_price": min(prices, default=None),
            "max_price": max(prices, default=None),
            "size_prices": size_prices,
        })
    return items


async def read_products_ids_by_keys(db, product_keys):
    if not product_keys:
        return {}
    stmt = text(
        "SELECT product_key, product_id FROM catalog.product WHERE product_key IN :keys"
    ).bindparams(bindparam("keys", expanding=True))
    result = await db.exec(stmt, params={"keys": product_keys})
    return {row["product_key"]: row["product_id"] for row in result.mappings().all()}
