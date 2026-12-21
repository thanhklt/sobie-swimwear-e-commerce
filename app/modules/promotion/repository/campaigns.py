"""Truy vấn bảng promotion.campaign qua SQLModel ORM (AGENTS.md Mục 2 & 3).

Cập nhật hạn mức đã dùng (campaign_used_amount) luôn dùng UPDATE nguyên tử chống race condition.
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

from sqlalchemy import Integer, case, cast, func, select as sa_select, update
from sqlmodel import col, select

from app.modules.promotion import models
from app.modules.promotion.repository import promotions as promotion_repository

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def _next_campaign_id(db: AsyncSession) -> str:
    await promotion_repository.create_a_promotion_lock(db)
    next_expr = (
        func.coalesce(
            func.max(cast(func.substr(models.Campaign.campaign_id, 4), Integer)),
            0,
        )
        + 1
    )
    next_no = int((await db.exec(select(next_expr))).one())
    if next_no > 9999:
        raise ValueError("Đã hết dải mã chiến dịch CD-0001 đến CD-9999.")
    return f"CD-{next_no:04d}"


async def create_a_campaign(db: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    campaign_id = await _next_campaign_id(db)
    row = models.Campaign(
        campaign_id=campaign_id,
        campaign_name=data["campaign_name"],
        campaign_description=data.get("campaign_description"),
        campaign_budget_amount=Decimal(int(data["budget_amount"])),
        campaign_used_amount=Decimal(0),
        campaign_start_date=data["start_date"],
        campaign_end_date=data["end_date"],
        campaign_status="ENABLED",
    )
    db.add(row)
    await db.flush()
    return {
        "campaign_key": row.campaign_key,
        "campaign_id": row.campaign_id,
        "campaign_name": row.campaign_name,
        "campaign_description": row.campaign_description,
        "campaign_budget_amount": int(row.campaign_budget_amount),
        "campaign_used_amount": int(row.campaign_used_amount),
        "campaign_start_date": row.campaign_start_date,
        "campaign_end_date": row.campaign_end_date,
        "campaign_status": row.campaign_status,
    }


async def read_campaigns(db: AsyncSession) -> list[dict[str, Any]]:
    c = models.Campaign
    p = models.Promotion
    statement = (
        sa_select(
            col(c.campaign_key).label("campaign_key"),
            col(c.campaign_id).label("campaign_id"),
            col(c.campaign_name).label("campaign_name"),
            col(c.campaign_description).label("campaign_description"),
            col(c.campaign_budget_amount).label("campaign_budget_amount"),
            col(c.campaign_used_amount).label("campaign_used_amount"),
            col(c.campaign_start_date).label("campaign_start_date"),
            col(c.campaign_end_date).label("campaign_end_date"),
            col(c.campaign_status).label("campaign_status"),
            func.count(col(p.promotion_key)).label("promotion_count"),
            func.coalesce(
                func.sum(case((col(p.promotion_type) == "PRODUCT", 1), else_=0)),
                0,
            ).label("product_count"),
            func.coalesce(
                func.sum(case((col(p.promotion_type) == "ORDER", 1), else_=0)),
                0,
            ).label("order_count"),
            func.coalesce(
                func.sum(case((col(p.promotion_type) == "CODE", 1), else_=0)),
                0,
            ).label("code_count"),
        )
        .select_from(c)
        .outerjoin(p, col(p.promotion_campaign_key) == col(c.campaign_key))
        .group_by(
            col(c.campaign_key),
            col(c.campaign_id),
            col(c.campaign_name),
            col(c.campaign_description),
            col(c.campaign_budget_amount),
            col(c.campaign_used_amount),
            col(c.campaign_start_date),
            col(c.campaign_end_date),
            col(c.campaign_status),
        )
        .order_by(col(c.campaign_start_date).desc(), col(c.campaign_id).desc())
    )
    rows = (await db.exec(statement)).mappings().all()
    return [dict(r) for r in rows]


async def read_a_campaign_by_id(
    db: AsyncSession, campaign_id: str, *, for_update: bool = False,
) -> dict[str, Any] | None:
    clean_id = (campaign_id or "").strip().upper()
    if not clean_id:
        return None
    stmt = select(models.Campaign).where(models.Campaign.campaign_id == clean_id)
    if for_update:
        stmt = stmt.with_for_update()
    row = (await db.exec(stmt)).one_or_none()
    if row is None:
        return None
    return {
        "campaign_key": row.campaign_key,
        "campaign_id": row.campaign_id,
        "campaign_name": row.campaign_name,
        "campaign_description": row.campaign_description,
        "campaign_budget_amount": int(row.campaign_budget_amount),
        "campaign_used_amount": int(row.campaign_used_amount),
        "campaign_start_date": row.campaign_start_date,
        "campaign_end_date": row.campaign_end_date,
        "campaign_status": row.campaign_status,
    }


async def update_a_campaign_to_disabled(db: AsyncSession, campaign_id: str) -> set[str] | None:
    clean_id = (campaign_id or "").strip().upper()
    stmt = (
        update(models.Campaign)
        .where(
            col(models.Campaign.campaign_id) == clean_id,
            col(models.Campaign.campaign_status) == "ENABLED",
        )
        .values(campaign_status="DISABLED")
        .returning(col(models.Campaign.campaign_key))
    )
    updated = (await db.exec(stmt)).first()
    if updated is None:
        return None
    campaign_key: UUID = updated[0]

    child_stmt = (
        update(models.Promotion)
        .where(
            col(models.Promotion.promotion_campaign_key) == campaign_key,
            col(models.Promotion.promotion_status) == "ENABLED",
        )
        .values(promotion_status="DISABLED")
        .returning(col(models.Promotion.promotion_type))
    )
    disabled_types = {row[0] for row in (await db.exec(child_stmt)).all()}
    return disabled_types


async def update_a_campaign_used_amount_increment(
    db: AsyncSession, campaign_key: Any, amount: int,
) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Atomic consume hạn mức ngân sách VND của chiến dịch trong transaction tạo đơn."""
    if amount <= 0:
        return "CONSUMED"
    spend = Decimal(int(amount))
    stmt = (
        update(models.Campaign)
        .where(
            col(models.Campaign.campaign_key) == campaign_key,
            col(models.Campaign.campaign_status) == "ENABLED",
            col(models.Campaign.campaign_used_amount) + spend <= col(models.Campaign.campaign_budget_amount),
        )
        .values(campaign_used_amount=col(models.Campaign.campaign_used_amount) + spend)
        .returning(
            col(models.Campaign.campaign_used_amount),
            col(models.Campaign.campaign_budget_amount),
        )
    )
    row = (await db.exec(stmt)).first()
    if row is None:
        return None
    return "EXHAUSTED" if row[0] >= row[1] else "CONSUMED"


async def update_a_campaign_used_amount_decrement(
    db: AsyncSession, campaign_key: Any, amount: int,
) -> bool:
    """Atomic refund hạn mức ngân sách VND của chiến dịch khi hủy đơn."""
    if amount <= 0:
        return False
    refund = Decimal(int(amount))
    stmt = (
        update(models.Campaign)
        .where(col(models.Campaign.campaign_key) == campaign_key)
        .values(
            campaign_used_amount=func.greatest(
                Decimal(0),
                col(models.Campaign.campaign_used_amount) - refund,
            )
        )
        .returning(col(models.Campaign.campaign_key))
    )
    return (await db.exec(stmt)).first() is not None
