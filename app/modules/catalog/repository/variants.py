import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import Uuid, and_, any_, bindparam, case, func, null, or_, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import models
from app.modules.catalog._hard_code_value import SIZES_BY_TYPE
from app.modules.catalog.repository import _queries
from app.modules.catalog.schemas import VariantSummary


_SIZE_ORDER = {
    name: rank
    for rank, name in enumerate(name for sizes in SIZES_BY_TYPE.values() for name in sizes)
}


def _variant_size_order():
    name = models.Size.size_name
    rank = case(_SIZE_ORDER, value=name, else_=len(_SIZE_ORDER))
    return rank, func.length(name), name, models.Variant.variant_id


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


async def read_variants_product_ids(
    db: AsyncSession, variant_keys: Iterable[UUID],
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


async def read_variants_for_inventory(
    db: AsyncSession, variant_keys: list[UUID], *, lock: bool = False,
) -> list[dict]:
    if not variant_keys:
        return []
    variant = models.Variant
    variants = variant.variant_key.in_(variant_keys)
    if lock:
        await read_variants_stock_for_update(db, variant_keys, mode="update")
    rows = await db.exec(_inventory_variants_query().where(variants).order_by(variant.variant_key))
    return [dict(row) for row in rows.mappings()]


def _stock_filters(q: str, category_key: UUID | None):
    product = models.Product
    conditions = []
    if term := q.strip():
        pattern = f"%{_queries._escape_like(term)}%"
        name_pattern = rf"(^|[^[:alnum:]_]){re.escape(term)}($|[^[:alnum:]_])"
        conditions.append(or_(
            func.unaccent(product.product_name).op("~*")(func.unaccent(name_pattern)),
            product.product_id.ilike(pattern, escape="\\"),
        ))
    if category_key is not None:
        conditions.append(models.Product.product_category_key == category_key)
    return conditions


async def read_products_for_inventory(
    db: AsyncSession, *, q: str, category_key: UUID | None, sort: str, status: str, offset: int, limit: int,
):
    product, variant = models.Product, models.Variant
    qty = variant.variant_quantity
    total = func.sum(qty)
    grouped = (
        select(product.product_key, product.product_name, product.product_id,
               product.product_category_key, total.label("total"))
        .join(variant, variant.variant_product_key == product.product_key)
        .where(*_stock_filters(q, category_key))
        .group_by(product.product_key)
    )
    if status:
        match = {"empty": qty == 0, "low": qty.between(1, 5), "available": qty > 5, "warning": qty <= 5}
        grouped = grouped.having(func.bool_or(match[status]))
    order = [product.product_name.desc() if sort == "name_desc" else product.product_name, product.product_id]
    if sort.startswith("quantity"):
        order.insert(0, total.desc() if sort == "quantity_desc" else total)
    count = (await db.exec(select(func.count()).select_from(grouped.subquery()))).one()
    products = (await db.exec(grouped.order_by(*order).offset(offset).limit(limit))).all()
    keys = [p.product_key for p in products]
    variants = (
        _inventory_variants_query().where(variant.variant_product_key.in_(keys))
        .order_by(variant.variant_product_key, *_variant_size_order())
    )
    return products, (await db.exec(variants)).all(), count


async def read_variants_for_inventory_page(
    db: AsyncSession, *, q: str = "", category_key: UUID | None = None,
    offset: int = 0, limit: int | None = 20, sort: str = "name_asc", max_quantity: int | None = None,
) -> tuple[list[dict], int]:
    product = models.Product
    variant = models.Variant
    conditions = _stock_filters(q, category_key)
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


async def read_variants_for_product(db: AsyncSession, product_key: UUID):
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


async def read_variants_for_cart(db: AsyncSession, variant_keys: Iterable[UUID]):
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


async def read_sizes_by_name(db: AsyncSession, names: tuple[str, ...]) -> dict[UUID, str]:
    size = models.Size
    query = select(size.size_key, size.size_name).where(size.size_name.in_(names))
    return dict((await db.exec(query)).all())


async def read_sizes_for_variants(
    db: AsyncSession, *, product_keys: list[UUID] | None = None, category_key: UUID | None = None,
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


async def read_variants_by_product_key(db: AsyncSession, product_key: UUID):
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


async def update_variants_prices(db: AsyncSession, prices: Mapping[UUID, int]) -> None:
    for key, price in sorted(prices.items()):
        await db.exec(
            update(models.Variant).where(models.Variant.variant_key == key).values(variant_sell_price=price),
        )


async def read_variants_existing_ids(db: AsyncSession, variant_ids: Iterable[str]) -> set[str]:
    variant = models.Variant
    query = select(variant.variant_id).where(variant.variant_id.in_(variant_ids))
    return set(await db.exec(query))


async def create_variants(db: AsyncSession, variants: list[models.Variant]) -> None:
    db.add_all(variants)


async def read_variants_keys_by_product_name(db: AsyncSession, q: str) -> list[UUID]:
    product, variant = models.Product, models.Variant
    query = (
        select(variant.variant_key)
        .join(product, variant.variant_product_key == product.product_key)
        .where(product.product_name.icontains(q, autoescape=True))
    )
    return list((await db.exec(query)).all())


async def read_variants_prices_for_products(
    db: AsyncSession, product_keys: Iterable[UUID],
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


async def read_variants_for_wishlist(db: AsyncSession, product_keys: Iterable[UUID]):
    query = select(
        models.Variant.variant_product_key, models.Variant.variant_key, models.Variant.variant_sell_price,
    ).where(
        models.Variant.variant_product_key.in_(list(product_keys)),
    )
    return (await db.exec(query)).all()


async def read_variants(
    db: AsyncSession, variant_keys: set[UUID]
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


async def read_variants_for_invoice(db, variant_keys):
    if not variant_keys:
        return {}
    image_url = (
        select(models.Gallery.gallery_url)
        .where(models.Gallery.gallery_product_key == models.Product.product_key)
        .order_by(models.Gallery.gallery_order_no, models.Gallery.gallery_key)
        .limit(1)
        .scalar_subquery()
    )
    query = (
        select(
            models.Variant.variant_key,
            models.Variant.variant_id,
            models.Product.product_id,
            models.Product.product_name,
            null().label("color_name"),
            models.Size.size_name,
            image_url.label("image_url"),
        )
        .select_from(models.Variant)
        .join(models.Product, models.Product.product_key == models.Variant.variant_product_key)
        .join(models.Size, models.Size.size_key == models.Variant.variant_size_key)
        .where(models.Variant.variant_key.in_(variant_keys))
    )
    result = await db.exec(query)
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
