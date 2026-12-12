"""Truy vấn promotion.* qua SQLModel ORM; mọi thao tác nhận session để ghép transaction với ordering.

Tăng / giảm lượt giữ UPDATE nguyên tử (chống race khi đặt / hủy đơn đồng thời).
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

from sqlalchemy import Integer, Numeric, String, Uuid, cast, func, literal, union_all, update
from sqlmodel import col, select

from app.modules.promotion import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def create_a_promotion_lock(db: AsyncSession) -> None:
    """Tuần tự hóa kiểm tra sản phẩm / mã voucher và cấp phát mã KM-xxxx trong transaction."""
    await db.exec(select(func.pg_advisory_xact_lock(64213, 1)))


async def _next_promotion_id(db: AsyncSession) -> str:
    await create_a_promotion_lock(db)
    next_expr = (
        func.coalesce(
            func.max(cast(func.substr(models.Promotion.promotion_id, 4), Integer)),
            0,
        )
        + 1
    )
    next_no = int((await db.exec(select(next_expr))).one())
    if next_no > 9999:
        raise ValueError("Đã hết dải mã khuyến mãi KM-0001 đến KM-9999.")
    return f"KM-{next_no:04d}"


async def create_a_promotion(db: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    promotion_id = await _next_promotion_id(db)
    row = models.Promotion(
        promotion_id=promotion_id,
        promotion_type=data["promotion_type"],
        promotion_quantity=data.get("quantity"),
        promotion_home_order_no=data.get("home_order_no"),
        promotion_start_date=data.get("start_date"),
        promotion_end_date=data.get("end_date"),
        promotion_status="ENABLED",
        promotion_used_amount=0,
    )
    db.add(row)
    await db.flush()

    if data["promotion_type"] == "PRODUCT":
        db.add(
            models.ProductPromotion(
                promotion_key=row.promotion_key,
                product_promotion_product_key=data["product_key"],
                product_promotion_discount_percentage=data["discount_percentage"],
                product_promotion_status="ENABLED",
            )
        )
    elif data["promotion_type"] == "ORDER":
        db.add(
            models.OrderPromotion(
                promotion_key=row.promotion_key,
                order_promotion_discount_percentage=data["discount_percentage"],
                order_promotion_thresh_price=Decimal(data["threshold_price"]),
            )
        )
    else:
        db.add(
            models.CodePromotion(
                promotion_key=row.promotion_key,
                code_promotion_code=data["code"],
                code_promotion_discount_percentage=data["discount_percentage"],
                code_promotion_thresh_price=Decimal(data["threshold_price"]),
            )
        )
    await db.flush()

    created = {
        "promotion_key": row.promotion_key,
        "promotion_id": promotion_id,
        "promotion_type": row.promotion_type,
        "promotion_status": row.promotion_status,
        "promotion_quantity": row.promotion_quantity,
        "promotion_home_order_no": row.promotion_home_order_no,
        "promotion_used_amount": row.promotion_used_amount,
        "promotion_start_date": row.promotion_start_date,
        "promotion_end_date": row.promotion_end_date,
    }
    created.update(data)
    return created


def _subtype_queries():
    base_cols = (
        col(models.Promotion.promotion_id).label("promotion_id"),
        col(models.Promotion.promotion_type).label("promotion_type"),
        col(models.Promotion.promotion_status).label("promotion_status"),
        col(models.Promotion.promotion_quantity).label("promotion_quantity"),
        col(models.Promotion.promotion_used_amount).label("promotion_used_amount"),
        col(models.Promotion.promotion_start_date).label("promotion_start_date"),
        col(models.Promotion.promotion_end_date).label("promotion_end_date"),
        col(models.Promotion.promotion_home_order_no).label("promotion_home_order_no"),
    )
    product_query = (
        select(
            *base_cols,
            col(models.ProductPromotion.product_promotion_discount_percentage).label("discount_percentage"),
            col(models.ProductPromotion.product_promotion_product_key).label("product_key"),
            cast(literal(None), String).label("code"),
            cast(literal(None), Numeric(12, 0)).label("threshold_price"),
        )
        .join(
            models.ProductPromotion,
            col(models.ProductPromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(models.Promotion.promotion_type == "PRODUCT")
    )
    order_query = (
        select(
            *base_cols,
            col(models.OrderPromotion.order_promotion_discount_percentage).label("discount_percentage"),
            cast(literal(None), Uuid).label("product_key"),
            cast(literal(None), String).label("code"),
            col(models.OrderPromotion.order_promotion_thresh_price).label("threshold_price"),
        )
        .join(
            models.OrderPromotion,
            col(models.OrderPromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(models.Promotion.promotion_type == "ORDER")
    )
    code_query = (
        select(
            *base_cols,
            col(models.CodePromotion.code_promotion_discount_percentage).label("discount_percentage"),
            cast(literal(None), Uuid).label("product_key"),
            col(models.CodePromotion.code_promotion_code).label("code"),
            col(models.CodePromotion.code_promotion_thresh_price).label("threshold_price"),
        )
        .join(
            models.CodePromotion,
            col(models.CodePromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(models.Promotion.promotion_type == "CODE")
    )
    return {"PRODUCT": product_query, "ORDER": order_query, "CODE": code_query}


async def read_promotions(db: AsyncSession, promotion_type: str | None = None) -> list[dict[str, Any]]:
    queries = _subtype_queries()
    if promotion_type in queries:
        statement = queries[promotion_type].order_by(
            col(models.Promotion.promotion_start_date).asc().nulls_first(),
            col(models.Promotion.promotion_id).asc(),
        )
    else:
        combined = union_all(queries["PRODUCT"], queries["ORDER"], queries["CODE"])
        statement = combined.order_by(
            combined.selected_columns.promotion_start_date.asc().nulls_first(),
            combined.selected_columns.promotion_id.asc(),
        )
    result = await db.exec(statement)
    return [dict(row) for row in result.mappings().all()]


async def read_code_promotions_for_home(db: AsyncSession, now: Any):
    query = (
        select(
            models.CodePromotion.code_promotion_code,
            models.CodePromotion.code_promotion_discount_percentage,
            models.CodePromotion.code_promotion_thresh_price,
            models.Promotion.promotion_start_date,
            models.Promotion.promotion_end_date,
            (col(models.Promotion.promotion_status) == "ENABLED").label("enabled"),
            (col(models.Promotion.promotion_used_amount) < col(models.Promotion.promotion_quantity)).label("has_uses"),
        )
        .join(
            models.Promotion,
            col(models.Promotion.promotion_key) == col(models.CodePromotion.promotion_key),
        )
        .where(
            models.Promotion.promotion_type == "CODE",
            col(models.Promotion.promotion_home_order_no).is_not(None),
            col(models.Promotion.promotion_end_date) > now,
        )
        .order_by(col(models.Promotion.promotion_home_order_no).asc(), col(models.Promotion.promotion_id).asc())
    )
    return (await db.exec(query)).all()


async def update_a_promotion_home_order_no(db: AsyncSession, promotion_id: str, home_order_no: int | None) -> bool:
    statement = (
        update(models.Promotion)
        .where(
            col(models.Promotion.promotion_id) == promotion_id,
            col(models.Promotion.promotion_type) == "CODE",
        )
        .values(promotion_home_order_no=home_order_no)
        .returning(col(models.Promotion.promotion_id))
    )
    return (await db.exec(statement)).first() is not None


async def read_promotion_home_orders(db: AsyncSession) -> list[tuple[str, int]]:
    statement = select(
        models.Promotion.promotion_id,
        models.Promotion.promotion_home_order_no,
    ).where(
        models.Promotion.promotion_type == "CODE",
        col(models.Promotion.promotion_home_order_no).is_not(None),
    )
    rows = (await db.exec(statement)).all()
    return [(promotion_id, order) for promotion_id, order in rows if order is not None]


async def update_promotions_home_order_no(db: AsyncSession, ordered_promotion_ids: list[str]) -> bool:
    """Cập nhật nguyên tử thứ tự hiển thị trang chủ 1..N cho các voucher được chọn."""
    if ordered_promotion_ids:
        existing_stmt = select(models.Promotion.promotion_id).where(
            col(models.Promotion.promotion_id).in_(ordered_promotion_ids),
            models.Promotion.promotion_type == "CODE",
        )
        found = set((await db.exec(existing_stmt)).all())
        if len(found) != len(ordered_promotion_ids):
            return False

    clear_stmt = update(models.Promotion).where(
        models.Promotion.promotion_type == "CODE",
        col(models.Promotion.promotion_home_order_no).is_not(None),
    )
    if ordered_promotion_ids:
        clear_stmt = clear_stmt.where(col(models.Promotion.promotion_id).not_in(ordered_promotion_ids))
    await db.exec(clear_stmt.values(promotion_home_order_no=None))

    for index, promo_id in enumerate(ordered_promotion_ids, start=1):
        await db.exec(
            update(models.Promotion)
            .where(
                models.Promotion.promotion_id == promo_id,
                models.Promotion.promotion_type == "CODE",
            )
            .values(promotion_home_order_no=index)
        )
    return True


async def read_a_product_promotion_exists_for_product(db: AsyncSession, product_key: UUID) -> bool:
    statement = (
        select(models.ProductPromotion.promotion_key)
        .where(
            models.ProductPromotion.product_promotion_product_key == product_key,
            models.ProductPromotion.product_promotion_status == "ENABLED",
        )
        .limit(1)
    )
    result = await db.exec(statement)
    return result.first() is not None


async def read_a_code_promotion_exists(db: AsyncSession, code: str) -> bool:
    statement = (
        select(models.CodePromotion.promotion_key)
        .where(func.lower(models.CodePromotion.code_promotion_code) == code.strip().lower())
        .limit(1)
    )
    result = await db.exec(statement)
    return result.first() is not None


async def update_a_promotion_to_disabled(db: AsyncSession, promotion_id: str) -> str | None:
    statement = (
        update(models.Promotion)
        .where(
            col(models.Promotion.promotion_id) == promotion_id,
            col(models.Promotion.promotion_status) == "ENABLED",
        )
        .values(promotion_status="DISABLED")
        .returning(col(models.Promotion.promotion_type))
    )
    row = (await db.exec(statement)).first()
    return row[0] if row is not None else None


async def read_a_promotion_for_product(db: AsyncSession, product_key: UUID) -> dict[str, Any] | None:
    statement = (
        select(models.Promotion, models.ProductPromotion)
        .join(
            models.ProductPromotion,
            col(models.ProductPromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(
            models.ProductPromotion.product_promotion_product_key == product_key,
            models.ProductPromotion.product_promotion_status == "ENABLED",
            models.Promotion.promotion_status == "ENABLED",
        )
    )
    result = await db.exec(statement)
    pair = result.first()
    if pair is None:
        return None
    promotion, product = pair
    return {
        "promotion_key": promotion.promotion_key,
        "promotion_id": promotion.promotion_id,
        "discount_percentage": product.product_promotion_discount_percentage,
    }


async def read_promotions_for_products(
    db: AsyncSession, product_keys: Iterable[UUID],
) -> dict[UUID, dict[str, Any]]:
    keys = list(product_keys)
    if not keys:
        return {}
    statement = (
        select(models.Promotion, models.ProductPromotion)
        .join(
            models.ProductPromotion,
            col(models.ProductPromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(
            col(models.ProductPromotion.product_promotion_product_key).in_(keys),
            models.ProductPromotion.product_promotion_status == "ENABLED",
            models.Promotion.promotion_status == "ENABLED",
        )
    )
    result = await db.exec(statement)
    return {
        product.product_promotion_product_key: {
            "promotion_key": promotion.promotion_key,
            "promotion_id": promotion.promotion_id,
            "discount_percentage": product.product_promotion_discount_percentage,
        }
        for promotion, product in result.all()
    }


async def read_a_product_promotion_discount(db: AsyncSession, promotion_key: Any) -> Decimal | None:
    statement = select(models.ProductPromotion).where(models.ProductPromotion.promotion_key == promotion_key)
    result = await db.exec(statement)
    row = result.one_or_none()
    return Decimal(row.product_promotion_discount_percentage) if row else None


async def read_promotions_eligible_for_order(db: AsyncSession, subtotal: int, now: Any) -> list[dict[str, Any]]:
    statement = (
        select(models.Promotion, models.OrderPromotion)
        .join(
            models.OrderPromotion,
            col(models.OrderPromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(
            models.Promotion.promotion_status == "ENABLED",
            col(models.Promotion.promotion_start_date) <= now,
            col(models.Promotion.promotion_end_date) > now,
            col(models.Promotion.promotion_used_amount) < col(models.Promotion.promotion_quantity),
            models.OrderPromotion.order_promotion_thresh_price <= subtotal,
        )
    )
    result = await db.exec(statement)
    return [
        {
            "promotion_key": promotion.promotion_key,
            "promotion_id": promotion.promotion_id,
            "promotion_quantity": promotion.promotion_quantity,
            "promotion_used_amount": promotion.promotion_used_amount,
            "discount_percentage": order.order_promotion_discount_percentage,
            "threshold_price": int(order.order_promotion_thresh_price),
        }
        for promotion, order in result.all()
    ]


async def read_a_promotion_by_code(db: AsyncSession, code: str) -> dict[str, Any] | None:
    statement = (
        select(models.Promotion, models.CodePromotion)
        .join(
            models.CodePromotion,
            col(models.CodePromotion.promotion_key) == col(models.Promotion.promotion_key),
        )
        .where(func.lower(models.CodePromotion.code_promotion_code) == code.strip().lower())
    )
    result = await db.exec(statement)
    pair = result.first()
    if pair is None:
        return None
    promotion, code_row = pair
    return {
        "promotion_key": promotion.promotion_key,
        "promotion_id": promotion.promotion_id,
        "promotion_status": promotion.promotion_status,
        "promotion_quantity": promotion.promotion_quantity,
        "promotion_used_amount": promotion.promotion_used_amount,
        "promotion_start_date": promotion.promotion_start_date,
        "promotion_end_date": promotion.promotion_end_date,
        "discount_percentage": code_row.code_promotion_discount_percentage,
        "threshold_price": int(code_row.code_promotion_thresh_price),
        "code": code_row.code_promotion_code,
    }


async def update_a_promotion_used_amount_increment(db: AsyncSession, promotion_key: Any) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Atomic consume — required for concurrent checkout (UC-31 AC-10)."""
    statement = (
        update(models.Promotion)
        .where(
            col(models.Promotion.promotion_key) == promotion_key,
            col(models.Promotion.promotion_status) == "ENABLED",
            col(models.Promotion.promotion_used_amount) < col(models.Promotion.promotion_quantity),
        )
        .values(promotion_used_amount=col(models.Promotion.promotion_used_amount) + 1)
        .returning(col(models.Promotion.promotion_used_amount), col(models.Promotion.promotion_quantity))
    )
    row = (await db.exec(statement)).first()
    if row is None:
        return None
    return "EXHAUSTED" if row[0] == row[1] else "CONSUMED"


async def update_a_promotion_used_amount_decrement(db: AsyncSession, promotion_key: Any) -> None:
    """Atomic refund — keep used_amount non-negative on cancel."""
    statement = (
        update(models.Promotion)
        .where(col(models.Promotion.promotion_key) == promotion_key)
        .values(promotion_used_amount=func.greatest(0, col(models.Promotion.promotion_used_amount) - 1))
    )
    await db.exec(statement)
