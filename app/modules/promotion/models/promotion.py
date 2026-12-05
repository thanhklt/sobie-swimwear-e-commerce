"""Model lưu trữ bảng gốc promotion.promotion — khớp infra/postgres/init.sql."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, UniqueConstraint, func, literal
from sqlmodel import Field, SQLModel


class Promotion(SQLModel, table=True):
    __tablename__ = "promotion"
    __table_args__ = (
        UniqueConstraint("promotion_key", "promotion_status", name="promotion_key_status_uq"),
        CheckConstraint(
            "promotion_home_order_no IS NULL OR (promotion_type = 'CODE' AND promotion_home_order_no > 0)",
            name="promotion_home_order_ck",
        ),
        CheckConstraint(
            "(promotion_type = 'PRODUCT' "
            "AND promotion_start_date IS NULL AND promotion_end_date IS NULL AND promotion_quantity IS NULL) "
            "OR (promotion_type IN ('ORDER', 'CODE') "
            "AND promotion_start_date IS NOT NULL AND promotion_end_date IS NOT NULL "
            "AND promotion_end_date > promotion_start_date "
            "AND promotion_quantity IS NOT NULL AND promotion_quantity > 0 "
            "AND promotion_used_amount <= promotion_quantity)",
            name="promotion_type_fields_ck",
        ),
        {"schema": "promotion"},
    )

    promotion_key: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
        sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    promotion_id: str = Field(
        max_length=10,
        unique=True,
        sa_column_args=(CheckConstraint("promotion_id ~ '^KM-[0-9]{4}$'"),),
    )
    promotion_type: str = Field(
        max_length=20,
        sa_column_args=(CheckConstraint("promotion_type IN ('PRODUCT', 'ORDER', 'CODE')"),),
    )
    promotion_quantity: int | None = Field(default=None)
    promotion_home_order_no: int | None = Field(default=None)
    promotion_used_amount: int = Field(
        default=0,
        sa_column_kwargs={"server_default": literal(0)},
        sa_column_args=(CheckConstraint("promotion_used_amount >= 0"),),
    )
    promotion_start_date: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    promotion_end_date: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    promotion_status: str = Field(
        default="ENABLED",
        max_length=20,
        sa_column_kwargs={"server_default": "ENABLED"},
        sa_column_args=(CheckConstraint("promotion_status IN ('ENABLED', 'DISABLED')"),),
    )
