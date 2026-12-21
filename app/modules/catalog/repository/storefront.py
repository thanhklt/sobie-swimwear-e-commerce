from uuid import UUID

from sqlalchemy import Uuid, and_, any_, bindparam, case, func, literal, or_, true, union_all
from sqlalchemy.dialects.postgresql import ARRAY, aggregate_order_by
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog.repository import variants as variant_repository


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


async def read_products_for_home(
    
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
            func.array_agg(aggregate_order_by(variant.variant_key, variant.variant_key)).label("variant_keys"),
            func.array_agg(aggregate_order_by(variant.variant_sell_price, variant.variant_key)).label("variant_prices"),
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
            variants.c.min_price, variants.c.max_price, variants.c.variant_keys, variants.c.variant_prices, image.label("image_url"),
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


async def read_products_for_storefront(db: AsyncSession):
    product, variant, gallery = models.Product, models.Variant, models.Gallery
    sellable = variant.variant_sell_price > 0
    size_order = variant_repository._variant_size_order()
    variants = (
        select(
            func.min(variant.variant_sell_price).filter(sellable).label("min_price"),
            func.max(variant.variant_sell_price).filter(sellable).label("max_price"),
            func.array_agg(aggregate_order_by(variant.variant_key, *size_order))
            .filter(sellable).label("variant_keys"),
            func.array_agg(aggregate_order_by(variant.variant_sell_price, *size_order))
            .filter(sellable).label("variant_prices"),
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
            variants.c.min_price, variants.c.max_price, variants.c.variant_keys, variants.c.variant_prices, variants.c.size_keys,
            variants.c.sellable_size_keys, variants.c.variant_size_names, image.label("image"),
        )
        .join(models.Gender, models.Gender.gender_key == product.product_gender_key)
        .join(variants, true())
        .where(product.product_status == "ACTIVE", variants.c.min_price.is_not(None))
    )
    return (await db.exec(query)).all()


async def read_products_related(
    db: AsyncSession, product_key: UUID, *, gender_key: UUID, category_key: UUID,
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


async def read_taxonomies_for_navigation(db: AsyncSession):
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


async def read_variants_for_cart(db, variant_keys):
    keys = bindparam("variant_keys", list(variant_keys), type_=ARRAY(Uuid))
    query = (
        select(
            models.Variant.variant_key,
            models.Variant.variant_id,
            models.Product.product_name,
            and_(
                models.Product.product_status == "ACTIVE",
                models.Variant.variant_sell_price > 0,
            ).label("sellable"),
        )
        .join(models.Product, models.Product.product_key == models.Variant.variant_product_key)
        .where(models.Variant.variant_key == any_(keys))
    )
    rows = await db.exec(query)
    return {row.variant_key: row for row in rows}
