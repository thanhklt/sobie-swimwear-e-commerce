"""Bảng hóa đơn đã phát hành."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class Invoice(SQLModel, table=True):
    __tablename__ = "invoice"
    __table_args__ = {"schema": "ordering"}

    invoice_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    invoice_id: str = Field(
        max_length=11, unique=True,
        sa_column_args=(CheckConstraint("invoice_id ~ '^HD-[0-9A-HJKMNP-TV-Z]{8}$'"),),
    )
    invoice_order_key: UUID = Field(
        unique=True, foreign_key="ordering.order.order_key", ondelete="RESTRICT",
    )
    invoice_created_date: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
    invoice_snapshot_json: dict[str, Any] = Field(sa_type=JSONB)
