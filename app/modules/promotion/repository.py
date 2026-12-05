"""Truy vấn promotion.* qua SQLModel; mọi thao tác nhận session để ghép transaction với ordering.

Tăng / giảm lượt giữ UPDATE nguyên tử (chống race khi đặt / hủy đơn đồng thời).
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

from sqlalchemy import func, null, text, union_all, update
from sqlmodel import col, select

from app.modules.promotion.models import (
    CodePromotion,
    OrderPromotion,
    ProductPromotion,
    Promotion,
)

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def _next_promotion_id(db: AsyncSession) -> str:
    # Serialize code allocation without adding a sequence/table to the schema.
    await db.exec(text("SELECT pg_advisory_xact_lock(64213, 1)"))
    result = await db.exec(text("""
        SELECT COALESCE(MAX(substring(promotion_id FROM 4)::integer), 0) + 1 AS next_no
        FROM promotion.promotion
    """))
    next_no = result.mappings().one()["next_no"]
    if next_no > 9999:
        raise ValueError("Đã hết dải mã khuyến mãi KM-0001 đến KM-9999.")
    return f"KM-{next_no:04d}"


async def create_promotion(db: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    promotion_id = await _next_promotion_id(db)
    row = Promotion(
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
        db.add(ProductPromotion(
            promotion_key=row.promotion_key,
            product_promotion_product_key=data["product_key"],
            product_promotion_discount_percentage=data["discount_percentage"],
        ))
    elif data["promotion_type"] == "ORDER":
        db.add(OrderPromotion(
            promotion_key=row.promotion_key,
            order_promotion_discount_percentage=data["discount_percentage"],
            order_promotion_thresh_price=data["threshold_price"],
        ))
    else:
        db.add(CodePromotion(
            promotion_key=row.promotion_key,
            code_promotion_code=data["code"],
            code_promotion_discount_percentage=data["discount_percentage"],
            code_promotion_thresh_price=data["threshold_price"],
        ))
    await db.flush()

    created = {
        "promotion_key": row.promotion_key,
        "promotion_id": promotion_id,
        "promotion_type": row.promotion_type,
        "promotion_status": row.promotion_status,
        "promotion_quantity": row.promotion_quantity,
        "promotion_used_amount": row.promotion_used_amount,
        "promotion_start_date": row.promotion_start_date,
        "promotion_end_date": row.promotion_end_date,
    }
    created.update(data)
    return created


async def list_promotions(db: AsyncSession, promotion_type: str | None = None) -> list[dict[str, Any]]:
    columns = (
        Promotion.promotion_id, Promotion.promotion_type, Promotion.promotion_status,
        Promotion.promotion_quantity, Promotion.promotion_used_amount,
        Promotion.promotion_start_date, Promotion.promotion_end_date, Promotion.promotion_home_order_no,
    )
    product_rows = (
        select(
            *columns, ProductPromotion.product_promotion_discount_percentage.label("discount_percentage"),
            ProductPromotion.product_promotion_product_key.label("product_key"),
            null().label("code"), null().label("threshold_price"),
        )
        .join(ProductPromotion, ProductPromotion.promotion_key == Promotion.promotion_key)
        .where(Promotion.promotion_type == "PRODUCT")
    )
    order_rows = select(
        *columns, OrderPromotion.order_promotion_discount_percentage,
        null(), null(), OrderPromotion.order_promotion_thresh_price,
    ).join(OrderPromotion, OrderPromotion.promotion_key == Promotion.promotion_key)
    code_rows = select(
        *columns, CodePromotion.code_promotion_discount_percentage,
        null(), CodePromotion.code_promotion_code, CodePromotion.code_promotion_thresh_price,
    ).join(CodePromotion, CodePromotion.promotion_key == Promotion.promotion_key)
    rows = union_all(product_rows, order_rows, code_rows).subquery()
    query = select(*rows.c).order_by(rows.c.promotion_start_date.nulls_first(), rows.c.promotion_id)
    if promotion_type is not None:
        query = query.where(rows.c.promotion_type == promotion_type)
    return [dict(row) for row in (await db.exec(query)).mappings()]


async def home_vouchers(db: AsyncSession, now):
    query = (
        select(
            CodePromotion.code_promotion_code,
            CodePromotion.code_promotion_discount_percentage,
            CodePromotion.code_promotion_thresh_price,
            Promotion.promotion_start_date,
            Promotion.promotion_end_date,
            (Promotion.promotion_status == "ENABLED").label("enabled"),
            (Promotion.promotion_used_amount < Promotion.promotion_quantity).label("has_uses"),
        )
        .join(Promotion, Promotion.promotion_key == CodePromotion.promotion_key)
        .where(
            Promotion.promotion_type == "CODE",
            col(Promotion.promotion_home_order_no).is_not(None),
            Promotion.promotion_end_date > now,
        )
        .order_by(Promotion.promotion_home_order_no, Promotion.promotion_id)
    )
    return (await db.exec(query)).all()


async def set_voucher_home_order(db: AsyncSession, promotion_id: str, home_order_no: int | None) -> bool:
    query = (
        update(Promotion)
        .where(Promotion.promotion_id == promotion_id, Promotion.promotion_type == "CODE")
        .values(promotion_home_order_no=home_order_no)
        .returning(Promotion.promotion_id)
    )
    return (await db.exec(query)).first() is not None


async def product_has_active_promotion(db: AsyncSession, product_key) -> bool:
    statement = (
        select(ProductPromotion.promotion_key)
        .join(Promotion, col(ProductPromotion.promotion_key) == col(Promotion.promotion_key))
        .where(
            ProductPromotion.product_promotion_product_key == product_key,
            Promotion.promotion_status == "ENABLED",
        )
        .limit(1)
    )
    result = await db.exec(statement)
    return result.first() is not None


async def code_promotion_exists(db: AsyncSession, code: str) -> bool:
    statement = (
        select(CodePromotion.promotion_key)
        .where(func.lower(CodePromotion.code_promotion_code) == code.strip().lower())
        .limit(1)
    )
    result = await db.exec(statement)
    return result.first() is not None


async def end_promotion(db: AsyncSession, promotion_id: str) -> str | None:
    statement = (
        update(Promotion)
        .where(Promotion.promotion_id == promotion_id, Promotion.promotion_status == "ENABLED")
        .values(promotion_status="DISABLED")
        .returning(Promotion.promotion_type)
    )
    row = (await db.exec(statement)).first()
    return row[0] if row is not None else None


async def product_promotion_for_product(db: AsyncSession, product_key) -> dict[str, Any] | None:
    statement = (
        select(Promotion, ProductPromotion)
        .join(ProductPromotion, col(ProductPromotion.promotion_key) == col(Promotion.promotion_key))
        .where(
            ProductPromotion.product_promotion_product_key == product_key,
            Promotion.promotion_status == "ENABLED",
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


async def product_promotions_for_products(
    db: AsyncSession, product_keys: Iterable[UUID],
) -> dict[UUID, dict[str, Any]]:
    keys = list(product_keys)
    if not keys:
        return {}
    statement = (
        select(Promotion, ProductPromotion)
        .join(ProductPromotion, col(ProductPromotion.promotion_key) == col(Promotion.promotion_key))
        .where(
            col(ProductPromotion.product_promotion_product_key).in_(keys),
            Promotion.promotion_status == "ENABLED",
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


async def product_promotion_discount(db: AsyncSession, promotion_key) -> Decimal | None:
    statement = select(ProductPromotion).where(ProductPromotion.promotion_key == promotion_key)
    result = await db.exec(statement)
    row = result.one_or_none()
    return Decimal(row.product_promotion_discount_percentage) if row else None


async def find_eligible_order_promotions(db: AsyncSession, subtotal: int, now: Any) -> list[dict[str, Any]]:
    statement = (
        select(Promotion, OrderPromotion)
        .join(OrderPromotion, col(OrderPromotion.promotion_key) == col(Promotion.promotion_key))
        .where(
            Promotion.promotion_status == "ENABLED",
            Promotion.promotion_start_date <= now,
            Promotion.promotion_end_date > now,
            Promotion.promotion_used_amount < Promotion.promotion_quantity,
            OrderPromotion.order_promotion_thresh_price <= subtotal,
        )
    )
    result = await db.exec(statement)
    rows = []
    for promotion, order in result.all():
        rows.append({
            "promotion_key": promotion.promotion_key,
            "promotion_id": promotion.promotion_id,
            "promotion_quantity": promotion.promotion_quantity,
            "promotion_used_amount": promotion.promotion_used_amount,
            "discount_percentage": order.order_promotion_discount_percentage,
            "threshold_price": int(order.order_promotion_thresh_price),
        })
    return rows


async def find_code_promotion(db: AsyncSession, code: str) -> dict[str, Any] | None:
    statement = (
        select(Promotion, CodePromotion)
        .join(CodePromotion, col(CodePromotion.promotion_key) == col(Promotion.promotion_key))
        .where(func.lower(CodePromotion.code_promotion_code) == code.strip().lower())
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


async def increment_used(db: AsyncSession, promotion_key: Any) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Atomic consume — required for concurrent checkout (UC-31 AC-10)."""
    statement = (
        update(Promotion)
        .where(
            Promotion.promotion_key == promotion_key,
            Promotion.promotion_status == "ENABLED",
            Promotion.promotion_used_amount < Promotion.promotion_quantity,
        )
        .values(promotion_used_amount=Promotion.promotion_used_amount + 1)
        .returning(Promotion.promotion_used_amount, Promotion.promotion_quantity)
    )
    row = (await db.exec(statement)).first()
    if row is None:
        return None
    return "EXHAUSTED" if row[0] == row[1] else "CONSUMED"


async def decrement_used(db: AsyncSession, promotion_key: Any) -> None:
    """Atomic refund — keep used_amount non-negative on cancel."""
    await db.exec(text("""
        UPDATE promotion.promotion
        SET promotion_used_amount = GREATEST(0, promotion_used_amount - 1)
        WHERE promotion_key = :promotion_key
    """), params={"promotion_key": promotion_key})
