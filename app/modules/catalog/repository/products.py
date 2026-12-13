from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import Integer, Uuid, any_, bindparam, cast, delete, func, literal, text, true
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog.repository import _queries
from app.modules.catalog.repository import taxonomy as taxonomy_repository
from app.modules.catalog.repository import variants as variant_repository


async def read_a_product(db: AsyncSession, product_id: str):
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


async def read_a_product_key(db: AsyncSession, product_id: str, *, include_inactive: bool) -> UUID | None:
    query = select(models.Product.product_key).where(models.Product.product_id == product_id)
    if not include_inactive:
        query = query.where(models.Product.product_status == "ACTIVE")
    return (await db.exec(query.with_for_update(read=True))).one_or_none()


async def read_galleries_for_product(db: AsyncSession, product_key: UUID) -> tuple[str, ...]:
    query = (
        select(models.Gallery.gallery_url)
        .where(models.Gallery.gallery_product_key == product_key)
        .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
    )
    return tuple(await db.exec(query))


async def read_a_product_by_key(
    db: AsyncSession, product_key: UUID, *, lock: bool = False,
) -> models.Product | None:
    query = select(models.Product).where(models.Product.product_key == product_key)
    if lock:
        query = query.with_for_update()
    return (await db.exec(query)).one_or_none()


async def read_galleries(db: AsyncSession, product_key: UUID) -> list[models.Gallery]:
    query = (
        select(models.Gallery)
        .where(models.Gallery.gallery_product_key == product_key)
        .order_by(models.Gallery.gallery_order_no)
    )
    return list(await db.exec(query))


async def read_products_for_staff(db: AsyncSession, q: str, limit: int) -> tuple[list[dict], int]:
    product, gallery = models.Product, models.Gallery
    condition = _queries._product_keyword(q, staff=True)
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


async def read_products(db: AsyncSession, filters: Mapping[str, Any], *, staff: bool = False):
    prices = _queries._product_sell_prices()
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
        query = query.where(_queries._product_keyword(keyword, staff=staff))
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
        await taxonomy_repository.read_products_taxonomies(db, "categories", [row[0].product_key for row in rows]) if staff and rows else {}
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
    db: AsyncSession, name: str, *, exclude_key: UUID | None = None,
) -> UUID | None:
    query = select(models.Product.product_key).where(
        func.lower(func.trim(models.Product.product_name)) == func.lower(name),
    )
    if exclude_key is not None:
        query = query.where(models.Product.product_key != exclude_key)
    return (await db.exec(query.limit(1))).first()


async def read_a_product_next_code(db: AsyncSession) -> int:
    await taxonomy_repository.create_a_catalog_lock(db, "catalog.product.code")
    suffix = cast(func.substr(models.Product.product_id, 4), Integer)
    return (await db.exec(select(func.coalesce(func.max(suffix), 0) + 1))).one()


async def create_a_product(db: AsyncSession, product: models.Product) -> UUID:
    db.add(product)
    await db.flush()
    assert product.product_key is not None
    return product.product_key


async def update_a_product(db: AsyncSession, product: models.Product) -> None:
    product.sqlmodel_update({"product_updated_at": func.now()})
    await db.flush()


async def update_galleries(
    db: AsyncSession, product_key: UUID, rows: Iterable[tuple[UUID | None, int, str]],
) -> None:
    await db.exec(delete(models.Gallery).where(models.Gallery.gallery_product_key == product_key))
    db.add_all([
        models.Gallery(gallery_key=gallery_key, gallery_product_key=product_key, gallery_order_no=order_no, gallery_url=url)
        for gallery_key, order_no, url in rows
    ])


async def read_galleries_referenced_urls(db: AsyncSession, urls: Iterable[str]) -> set[str]:
    query = select(models.Gallery.gallery_url).where(models.Gallery.gallery_url.in_(list(urls)))
    return set(await db.exec(query))


async def read_products_by_keys(db: AsyncSession, product_keys: Iterable[UUID]):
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


async def read_products_thumbnails(
    db: AsyncSession, product_codes: set[str]
) -> dict[str, str]:
    statement = (
        select(models.Product.product_id, models.Gallery.gallery_url)
        .select_from(models.Product)
        .join(models.Gallery, models.Gallery.gallery_product_key == models.Product.product_key)
        .where(models.Product.product_id.in_(product_codes), models.Gallery.gallery_order_no == 1)
    )
    return {code: url for code, url in await db.exec(statement)}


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
    prices_by_key = await variant_repository.read_variants_prices_for_products(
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
