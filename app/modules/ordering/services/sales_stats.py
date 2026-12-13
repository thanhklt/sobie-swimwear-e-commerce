"""UC-37 số liệu bán hàng cho reporting và số bán theo biến thể cho tồn kho (gọi qua facade)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.ordering.repository import stats as stats_repository
from app.modules.ordering.schemas import SalesStats


# UC-37 Xem dashboard — Main Flow 3.1–3.4, AC-1–AC-3 và AC-9
# specs/use-cases/reporting/UC-37-view-dashboard.md
async def get_sales_stats(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> SalesStats:
    return await stats_repository.read_sales_stats(db, starts_at, ends_before)


async def get_variant_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    return await stats_repository.read_variant_revenues(db, starts_at, ends_before)


async def get_customer_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    return await stats_repository.read_customer_revenues(db, starts_at, ends_before)


async def get_staff_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID | None, int]:
    return await stats_repository.read_staff_revenues(db, starts_at, ends_before)


async def delivered_variant_sales(db, since: datetime):
    return await stats_repository.read_delivered_variant_sales(db, since)
