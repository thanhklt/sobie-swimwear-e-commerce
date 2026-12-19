"""Model lưu trữ bảng chiến dịch promotion.campaign — khớp infra/postgres/init.sql."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, func, literal
from sqlmodel import Field, SQLModel


class Campaign(SQLModel, table=True):
    __tablename__ = "campaign"
    __table_args__ = (
        CheckConstraint("campaign_end_date > campaign_start_date", name="campaign_dates_ck"),
        CheckConstraint("campaign_used_amount <= campaign_budget_amount", name="campaign_budget_used_ck"),
        {"schema": "promotion"},
    )

    campaign_key: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
        sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    campaign_id: str = Field(
        max_length=10,
        unique=True,
        sa_column_args=(CheckConstraint("campaign_id ~ '^CD-[0-9]{4}$'"),),
    )
    campaign_name: str = Field(
        max_length=255,
        sa_column_args=(CheckConstraint("btrim(campaign_name) <> ''"),),
    )
    campaign_description: str | None = Field(default=None)
    campaign_budget_amount: Decimal = Field(
        max_digits=12,
        decimal_places=0,
        sa_column_args=(CheckConstraint("campaign_budget_amount > 0"),),
    )
    campaign_used_amount: Decimal = Field(
        default=Decimal(0),
        max_digits=12,
        decimal_places=0,
        sa_column_kwargs={"server_default": literal(0)},
        sa_column_args=(CheckConstraint("campaign_used_amount >= 0"),),
    )
    campaign_start_date: datetime = Field(sa_type=DateTime(timezone=True))
    campaign_end_date: datetime = Field(sa_type=DateTime(timezone=True))
    campaign_status: str = Field(
        default="ENABLED",
        max_length=20,
        sa_column_kwargs={"server_default": "ENABLED"},
        sa_column_args=(CheckConstraint("campaign_status IN ('ENABLED', 'DISABLED')"),),
    )
