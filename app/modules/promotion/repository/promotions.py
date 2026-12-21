"""Truy vấn promotion.* qua SQLModel ORM; mọi thao tác nhận session để ghép transaction với ordering.

Tăng / giảm lượt giữ UPDATE nguyên tử (chống race khi đặt / hủy đơn đồng thời).
Mọi khuyến mãi con gắn bắt buộc với bảng cha promotion.campaign và kế thừa 100% thời gian chiến dịch.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

from sqlalchemy import Integer, Numeric, String, Uuid, cast, func, literal, union_all, update
from sqlmodel import col, select

from app.modules.promotion import models

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def create_a_promotion_lock(db: AsyncSession) -> None:
    """Tuần tự hóa kiểm tra sản phẩm / mã voucher và cấp phát mã CD-xxxx / KM-xxxx trong transaction."""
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
        promotion_campaign_key=data["campaign_key"],
        promotion_type=data["promotion_type"],
        promotion_quantity=data.get("quantity"),
        promotion_home_order_no=data.get("home_order_no"),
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
        "promotion_campaign_key": row.promotion_campaign_key,
        "promotion_id": promotion_id,
        "promotion_type": row.promotion_type,
        "promotion_status": row.promotion_status,
        "promotion_quantity": row.promotion_quantity,
        "promotion_home_order_no": row.promotion_home_order_no,
        "promotion_used_amount": row.promotion_used_amount,
        "promotion_start_date": data.get("start_date"),
        "promotion_end_date": data.get("end_date"),
    }
    created.update(data)
    return created


def _subtype_queries(campaign_id: str | None = None):
    c = models.Campaign
    p = models.Promotion
    base_cols = (
        col(p.promotion_id).label("promotion_id"),
        col(p.promotion_type).label("promotion_type"),
        col(p.promotion_status).label("promotion_status"),
        col(p.promotion_quantity).label("promotion_quantity"),
        col(p.promotion_used_amount).label("promotion_used_amount"),
        col(p.promotion_home_order_no).label("promotion_home_order_no"),
        col(c.campaign_key).label("campaign_key"),
        col(c.campaign_id).label("campaign_id"),
        col(c.campaign_name).label("campaign_name"),
        col(c.campaign_status).label("campaign_status"),
        col(c.campaign_budget_amount).label("campaign_budget_amount"),
        col(c.campaign_used_amount).label("campaign_used_amount"),
        col(c.campaign_start_date).label("promotion_start_date"),
        col(c.campaign_end_date).label("promotion_end_date"),
    )

    def _with_campaign(stmt):
        joined = stmt.join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        if campaign_id:
            joined = joined.where(col(c.campaign_id) == campaign_id)
        return joined

    product_query = _with_campaign(
        select(
            *base_cols,
            col(models.ProductPromotion.product_promotion_discount_percentage).label("discount_percentage"),
            col(models.ProductPromotion.product_promotion_product_key).label("product_key"),
            cast(literal(None), String).label("code"),
            cast(literal(None), Numeric(12, 0)).label("threshold_price"),
        )
        .join(
            models.ProductPromotion,
            col(models.ProductPromotion.promotion_key) == col(p.promotion_key),
        )
        .where(p.promotion_type == "PRODUCT")
    )
    order_query = _with_campaign(
        select(
            *base_cols,
            col(models.OrderPromotion.order_promotion_discount_percentage).label("discount_percentage"),
            cast(literal(None), Uuid).label("product_key"),
            cast(literal(None), String).label("code"),
            col(models.OrderPromotion.order_promotion_thresh_price).label("threshold_price"),
        )
        .join(
            models.OrderPromotion,
            col(models.OrderPromotion.promotion_key) == col(p.promotion_key),
        )
        .where(p.promotion_type == "ORDER")
    )
    code_query = _with_campaign(
        select(
            *base_cols,
            col(models.CodePromotion.code_promotion_discount_percentage).label("discount_percentage"),
            cast(literal(None), Uuid).label("product_key"),
            col(models.CodePromotion.code_promotion_code).label("code"),
            col(models.CodePromotion.code_promotion_thresh_price).label("threshold_price"),
        )
        .join(
            models.CodePromotion,
            col(models.CodePromotion.promotion_key) == col(p.promotion_key),
        )
        .where(p.promotion_type == "CODE")
    )
    return {"PRODUCT": product_query, "ORDER": order_query, "CODE": code_query}


async def read_promotions(
    db: AsyncSession,
    promotion_type: str | None = None,
    campaign_id: str | None = None,
) -> list[dict[str, Any]]:
    clean_campaign = (campaign_id or "").strip().upper() or None
    queries = _subtype_queries(clean_campaign)
    if promotion_type in queries:
        statement = queries[promotion_type].order_by(
            col(models.Campaign.campaign_start_date).asc(),
            col(models.Promotion.promotion_id).asc(),
        )
    else:
        combined = union_all(queries["PRODUCT"], queries["ORDER"], queries["CODE"])
        statement = combined.order_by(
            combined.selected_columns.promotion_start_date.asc(),
            combined.selected_columns.promotion_id.asc(),
        )
    result = await db.exec(statement)
    return [dict(row) for row in result.mappings().all()]


async def read_code_promotions_for_home(db: AsyncSession, now: Any):
    c = models.Campaign
    p = models.Promotion
    query = (
        select(
            models.CodePromotion.code_promotion_code,
            models.CodePromotion.code_promotion_discount_percentage,
            models.CodePromotion.code_promotion_thresh_price,
            c.campaign_start_date,
            c.campaign_end_date,
            ((col(p.promotion_status) == "ENABLED") & (col(c.campaign_status) == "ENABLED")).label("enabled"),
            (
                (col(p.promotion_used_amount) < col(p.promotion_quantity))
                & (col(c.campaign_used_amount) < col(c.campaign_budget_amount))
            ).label("has_uses"),
        )
        .join(p, col(p.promotion_key) == col(models.CodePromotion.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            p.promotion_type == "CODE",
            col(p.promotion_home_order_no).is_not(None),
            col(c.campaign_end_date) > now,
        )
        .order_by(col(p.promotion_home_order_no).asc(), col(p.promotion_id).asc())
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


async def read_a_product_promotion_conflict(
    db: AsyncSession,
    product_key: UUID,
    start_date: datetime,
    end_date: datetime,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Kiểm tra sản phẩm có đang thuộc một KM sản phẩm khác chưa kết thúc mà thời gian chiến dịch giao nhau không."""
    now = now or datetime.now(UTC)
    c = models.Campaign
    p = models.Promotion
    pp = models.ProductPromotion
    statement = (
        select(p.promotion_id, c.campaign_id, c.campaign_name)
        .join(pp, col(pp.promotion_key) == col(p.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            pp.product_promotion_product_key == product_key,
            p.promotion_status == "ENABLED",
            c.campaign_status == "ENABLED",
            col(c.campaign_end_date) > now,
            col(c.campaign_start_date) < end_date,
            col(c.campaign_end_date) > start_date,
        )
        .order_by(col(p.promotion_id).asc())
        .limit(1)
    )
    row = (await db.exec(statement)).first()
    if row is None:
        return None
    return {
        "promotion_id": row[0],
        "campaign_id": row[1],
        "campaign_name": row[2],
    }


async def read_a_product_promotion_exists_for_product(
    db: AsyncSession,
    product_key: UUID,
    *,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    now: datetime | None = None,
) -> bool:
    current = now or datetime.now(UTC)
    start = start_date or current
    end = end_date or (current + timedelta(days=36500))
    return await read_a_product_promotion_conflict(db, product_key, start, end, current) is not None


async def read_product_promotions_open_windows(
    db: AsyncSession, now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Đọc mọi KM sản phẩm chưa kết thúc kèm khoảng thời gian chiến dịch cho bảng chọn sản phẩm trên Portal."""
    current = now or datetime.now(UTC)
    c = models.Campaign
    p = models.Promotion
    pp = models.ProductPromotion
    statement = (
        select(
            pp.product_promotion_product_key,
            p.promotion_id,
            pp.product_promotion_discount_percentage,
            c.campaign_id,
            c.campaign_name,
            c.campaign_start_date,
            c.campaign_end_date,
        )
        .join(p, col(p.promotion_key) == col(pp.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            p.promotion_status == "ENABLED",
            c.campaign_status == "ENABLED",
            col(c.campaign_end_date) > current,
        )
        .order_by(col(c.campaign_start_date).asc(), col(p.promotion_id).asc())
    )
    rows = (await db.exec(statement)).all()
    return [
        {
            "product_key": prod_key,
            "promotion_id": promo_id,
            "discount_percentage": pct,
            "campaign_id": cid,
            "campaign_name": cname,
            "start_date": sdate,
            "end_date": edate,
        }
        for prod_key, promo_id, pct, cid, cname, sdate, edate in rows
    ]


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


async def read_a_promotion_for_product(
    db: AsyncSession, product_key: UUID, now: datetime | None = None,
) -> dict[str, Any] | None:
    current = now or datetime.now(UTC)
    c = models.Campaign
    p = models.Promotion
    pp = models.ProductPromotion
    statement = (
        select(p, pp, c)
        .join(pp, col(pp.promotion_key) == col(p.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            pp.product_promotion_product_key == product_key,
            p.promotion_status == "ENABLED",
            c.campaign_status == "ENABLED",
            col(c.campaign_start_date) <= current,
            col(c.campaign_end_date) > current,
            col(c.campaign_used_amount) < col(c.campaign_budget_amount),
        )
        .limit(1)
    )
    pair = (await db.exec(statement)).first()
    if pair is None:
        return None
    promotion, product, campaign = pair
    return {
        "promotion_key": promotion.promotion_key,
        "promotion_id": promotion.promotion_id,
        "discount_percentage": product.product_promotion_discount_percentage,
        "campaign_key": campaign.campaign_key,
        "campaign_id": campaign.campaign_id,
        "campaign_remaining_budget": int(campaign.campaign_budget_amount - campaign.campaign_used_amount),
    }


async def read_promotions_for_products(
    db: AsyncSession, product_keys: Iterable[UUID], now: datetime | None = None,
) -> dict[UUID, dict[str, Any]]:
    keys = list(product_keys)
    if not keys:
        return {}
    current = now or datetime.now(UTC)
    c = models.Campaign
    p = models.Promotion
    pp = models.ProductPromotion
    statement = (
        select(p, pp, c)
        .join(pp, col(pp.promotion_key) == col(p.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            col(pp.product_promotion_product_key).in_(keys),
            p.promotion_status == "ENABLED",
            c.campaign_status == "ENABLED",
            col(c.campaign_start_date) <= current,
            col(c.campaign_end_date) > current,
            col(c.campaign_used_amount) < col(c.campaign_budget_amount),
        )
    )
    result = await db.exec(statement)
    return {
        product.product_promotion_product_key: {
            "promotion_key": promotion.promotion_key,
            "promotion_id": promotion.promotion_id,
            "discount_percentage": product.product_promotion_discount_percentage,
            "campaign_key": campaign.campaign_key,
            "campaign_id": campaign.campaign_id,
            "campaign_remaining_budget": int(campaign.campaign_budget_amount - campaign.campaign_used_amount),
        }
        for promotion, product, campaign in result.all()
    }


async def read_a_product_promotion_discount(db: AsyncSession, promotion_key: Any) -> Decimal | None:
    statement = select(models.ProductPromotion).where(models.ProductPromotion.promotion_key == promotion_key)
    result = await db.exec(statement)
    row = result.one_or_none()
    return Decimal(row.product_promotion_discount_percentage) if row else None


async def read_a_promotion_campaign_key(db: AsyncSession, promotion_key: Any) -> UUID | None:
    statement = select(models.Promotion.promotion_campaign_key).where(
        models.Promotion.promotion_key == promotion_key
    )
    return (await db.exec(statement)).one_or_none()


async def read_product_promotions_for_refund(
    db: AsyncSession, promotion_keys: Iterable[UUID],
) -> dict[UUID, tuple[UUID, Decimal]]:
    keys = list(set(promotion_keys))
    if not keys:
        return {}
    p = models.Promotion
    pp = models.ProductPromotion
    statement = (
        select(p.promotion_key, p.promotion_campaign_key, pp.product_promotion_discount_percentage)
        .join(pp, col(pp.promotion_key) == col(p.promotion_key))
        .where(col(p.promotion_key).in_(keys))
    )
    rows = (await db.exec(statement)).all()
    return {
        promo_key: (campaign_key, Decimal(pct))
        for promo_key, campaign_key, pct in rows
    }


async def read_promotions_eligible_for_order(db: AsyncSession, subtotal: int, now: Any) -> list[dict[str, Any]]:
    c = models.Campaign
    p = models.Promotion
    op = models.OrderPromotion
    statement = (
        select(p, op, c)
        .join(op, col(op.promotion_key) == col(p.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(
            p.promotion_status == "ENABLED",
            c.campaign_status == "ENABLED",
            col(c.campaign_start_date) <= now,
            col(c.campaign_end_date) > now,
            col(p.promotion_used_amount) < col(p.promotion_quantity),
            col(c.campaign_used_amount) < col(c.campaign_budget_amount),
            op.order_promotion_thresh_price <= subtotal,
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
            "campaign_key": campaign.campaign_key,
            "campaign_id": campaign.campaign_id,
            "campaign_remaining_budget": int(campaign.campaign_budget_amount - campaign.campaign_used_amount),
        }
        for promotion, order, campaign in result.all()
    ]


async def read_a_promotion_by_code(db: AsyncSession, code: str) -> dict[str, Any] | None:
    c = models.Campaign
    p = models.Promotion
    cp = models.CodePromotion
    statement = (
        select(p, cp, c)
        .join(cp, col(cp.promotion_key) == col(p.promotion_key))
        .join(c, col(c.campaign_key) == col(p.promotion_campaign_key))
        .where(func.lower(cp.code_promotion_code) == code.strip().lower())
    )
    pair = (await db.exec(statement)).first()
    if pair is None:
        return None
    promotion, code_row, campaign = pair
    return {
        "promotion_key": promotion.promotion_key,
        "promotion_id": promotion.promotion_id,
        "promotion_status": promotion.promotion_status,
        "promotion_quantity": promotion.promotion_quantity,
        "promotion_used_amount": promotion.promotion_used_amount,
        "promotion_start_date": campaign.campaign_start_date,
        "promotion_end_date": campaign.campaign_end_date,
        "campaign_key": campaign.campaign_key,
        "campaign_id": campaign.campaign_id,
        "campaign_status": campaign.campaign_status,
        "campaign_budget_amount": int(campaign.campaign_budget_amount),
        "campaign_used_amount": int(campaign.campaign_used_amount),
        "campaign_remaining_budget": int(campaign.campaign_budget_amount - campaign.campaign_used_amount),
        "discount_percentage": code_row.code_promotion_discount_percentage,
        "threshold_price": int(code_row.code_promotion_thresh_price),
        "code": code_row.code_promotion_code,
    }


async def update_a_promotion_used_amount_increment(
    db: AsyncSession, promotion_key: Any,
) -> Literal["CONSUMED", "EXHAUSTED"] | None:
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
