from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import case, delete, func, literal, or_, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog.repository import _queries
from app.modules.catalog.repository import variants as variant_repository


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


def _normalized_taxonomy_name(name):
    return func.lower(func.regexp_replace(func.trim(name), "[[:space:]]+", " ", "g"))


async def read_products_taxonomies(db: AsyncSession, kind: str, product_keys: Iterable[UUID]):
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


async def read_categories_for_inventory(db: AsyncSession) -> list[dict]:
    category = models.Category
    rows = await db.exec(
        select(category.category_key, category.category_name).order_by(category.category_name, category.category_key)
    )
    return [dict(row) for row in rows.mappings()]


async def read_taxonomies(db: AsyncSession, kind: str, q: str = ""):
    _, key_column, name_column = _TAXONOMIES[kind]
    query = select(key_column.label("key"), name_column.label("name")).order_by(name_column, key_column)
    if kind == "categories":
        query = query.add_columns(models.Category.category_size_type.label("size_type"))
    elif kind == "sizes":
        query = query.order_by(None).order_by(
            case(variant_repository._SIZE_ORDER, value=name_column, else_=len(variant_repository._SIZE_ORDER)), name_column, key_column,
        )
    if q:
        escaped = _queries._escape_like(q)
        query = query.where(_normalized_taxonomy_name(name_column).ilike(f"%{escaped}%", escape="\\"))
    return [dict(row) for row in (await db.exec(query)).mappings()]


async def read_collections_for_staff(db: AsyncSession):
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


async def read_collections_for_update(db: AsyncSession, keys: list[UUID]) -> list[models.Collection]:
    collection = models.Collection
    query = (
        select(collection)
        .where(or_(collection.collection_home_order_no.is_not(None), collection.collection_key.in_(keys)))
        .order_by(collection.collection_key)
        .with_for_update()
    )
    return list(await db.exec(query))


async def update_collections_home_order(
    db: AsyncSession, locked: list[models.Collection], ordered: list[models.Collection],
) -> None:
    for item in locked:
        item.collection_home_order_no = None
    await db.flush()
    for position, item in enumerate(ordered, 1):
        item.collection_home_order_no = position


async def read_a_collection_banner_exists(db: AsyncSession, image_url: str) -> bool:
    collection = models.Collection
    query = select(collection.collection_key).where(collection.collection_banner_image_url == image_url)
    return (await db.exec(query.limit(1))).first() is not None


async def read_taxonomies_by_names(db: AsyncSession, kind: str, names: list[str]):
    _, key_column, name_column = _TAXONOMIES[kind]
    query = (
        select(key_column, name_column)
        .where(_normalized_taxonomy_name(name_column).in_(
            [_normalized_taxonomy_name(name) for name in names]
        ))
        .order_by(name_column, key_column)
    )
    return [{"key": key, "name": name} for key, name in await db.exec(query)]


async def read_a_taxonomy(db: AsyncSession, kind: str, item_key: UUID, *, lock: bool = False, key_share: bool = False):
    model, key_column, _ = _TAXONOMIES[kind]
    query = select(model).where(key_column == item_key)
    if key_share:
        query = query.with_for_update(read=True, key_share=True)
    elif lock:
        query = query.with_for_update()
    return (await db.exec(query)).one_or_none()


async def read_a_taxonomy_by_name(
    db: AsyncSession, kind: str, name: str, *, exclude_key: UUID | None = None,
) -> UUID | None:
    _, key_column, name_column = _TAXONOMIES[kind]
    normalized_name = _normalized_taxonomy_name(name_column)
    query = select(key_column).where(normalized_name == func.lower(name))
    if exclude_key is not None:
        query = query.where(key_column != exclude_key)
    return (await db.exec(query.limit(1))).first()


async def read_product_counts_by_taxonomy(db: AsyncSession, kind: str) -> dict[UUID, int]:
    taxon_column = (
        models.Product.product_category_key if kind == "categories" else _COLLECTION_MEMBERSHIP[2]
    )
    return dict((await db.exec(select(taxon_column, func.count()).group_by(taxon_column))).all())


async def read_products_by_taxonomy(
    db: AsyncSession, kind: str, item_key: UUID, *, q: str, candidates: bool = False,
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
        conditions.append(_queries._product_keyword(q, staff=True))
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
        prices = _queries._product_sell_prices()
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


async def read_a_product_count_by_keys(db: AsyncSession, keys: list[UUID]) -> int:
    product_key = models.Product.product_key
    return (await db.exec(select(func.count()).where(product_key.in_(keys)))).one()


async def create_product_collections(db: AsyncSession, item_key: UUID, keys: list[UUID]) -> int:
    model, product_column, taxon_column = _COLLECTION_MEMBERSHIP
    query = (
        insert(model)
        .values([{product_column.key: key, taxon_column.key: item_key} for key in keys])
        .on_conflict_do_nothing(index_elements=[product_column, taxon_column])
        .returning(product_column)
    )
    return len((await db.exec(query)).all())


async def delete_product_collections(db: AsyncSession, item_key: UUID, keys: list[UUID]) -> int:
    model, product_column, taxon_column = _COLLECTION_MEMBERSHIP
    query = delete(model).where(taxon_column == item_key, product_column.in_(keys)).returning(product_column)
    return len((await db.exec(query)).all())


async def create_a_category(db: AsyncSession, name: str, size_type: str) -> UUID:
    item = models.Category(category_name=name, category_size_type=size_type)
    db.add(item)
    await db.flush()
    assert item.category_key is not None
    return item.category_key


async def update_a_category(
    db: AsyncSession, item: models.Category, name: str, size_type: str,
) -> None:
    item.sqlmodel_update({"category_name": name, "category_size_type": size_type})
    db.add(item)


async def read_categories_size_types(db: AsyncSession, keys: list[UUID]) -> set[str]:
    category, product = models.Category, models.Product
    query = (
        select(category.category_size_type)
        .join(product, product.product_category_key == category.category_key)
        .where(product.product_key.in_(keys))
        .distinct()
    )
    return set(await db.exec(query))


async def update_products_category(db: AsyncSession, category_key: UUID, keys: list[UUID]) -> int:
    product = models.Product
    query = (
        update(product)
        .where(product.product_key.in_(keys), product.product_category_key != category_key)
        .values(product_category_key=category_key, product_updated_at=func.now())
        .returning(product.product_key)
    )
    return len((await db.exec(query)).all())


async def create_a_collection(
    db: AsyncSession, name: str, image_url: str | None, description: str | None,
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
    db: AsyncSession, collection: models.Collection,
    name: str, image_url: str | None, description: str | None,
) -> None:
    collection.collection_name = name
    collection.collection_banner_image_url = image_url
    collection.collection_banner_description = description
    db.add(collection)


async def delete_a_taxonomy(db: AsyncSession, kind: str, item_key: UUID) -> None:
    model, key_column, _ = _TAXONOMIES[kind]
    await db.exec(delete(model).where(key_column == item_key))


async def create_a_catalog_lock(db: AsyncSession, scope: str) -> None:
    await db.exec(select(func.pg_advisory_xact_lock(func.hashtextextended(scope, 0))))
