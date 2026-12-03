"""Model lưu trữ của module ordering (schema PostgreSQL `ordering`), theo
specs/entity-model/data_model_v2.dbml.
"""


from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Text, UniqueConstraint, func
from sqlmodel import Field, SQLModel

_ORDER_STATES = "('PENDING', 'CONFIRMED', 'AWAITING_PICKUP', 'SHIPPING', 'DELIVERED', 'DELIVERY_FAILED', 'CANCELLED')"


class OrderDetail(SQLModel, table=True):
    __tablename__ = "order_detail"
    __table_args__ = (
        UniqueConstraint("order_detail_order_key", "order_detail_variant_key", name="order_detail_order_variant_uq"),
        CheckConstraint("order_detail_quantity > 0"),
        CheckConstraint("order_detail_unit_price >= 0"),
        CheckConstraint("order_detail_cost_price >= 0"),
        {"schema": "ordering"},
    )

    order_detail_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    order_detail_order_key: UUID = Field(foreign_key="ordering.order.order_key", ondelete="CASCADE")
    order_detail_variant_key: UUID = Field(foreign_key="catalog.variant.variant_key", ondelete="RESTRICT")
    order_detail_quantity: int
    order_detail_unit_price: Decimal = Field(max_digits=12, decimal_places=0)
    order_detail_product_promotion_key: UUID | None = Field(
        default=None, foreign_key="promotion.product_promotion.promotion_key", ondelete="RESTRICT",
    )
    order_detail_cost_price: Decimal = Field(max_digits=12, decimal_places=0)


class OrderStatusHistory(SQLModel, table=True):
    __tablename__ = "order_status_history"
    __table_args__ = (
        CheckConstraint(f"order_status_history_from_value IN {_ORDER_STATES}"),
        CheckConstraint(f"order_status_history_to_value IN {_ORDER_STATES}"),
        CheckConstraint("order_status_history_source IN ('CUSTOMER', 'EMPLOYEE', 'SYSTEM', 'SHIPPING_SIMULATOR')"),
        {"schema": "ordering"},
    )

    order_status_history_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    order_status_history_order_key: UUID = Field(foreign_key="ordering.order.order_key", ondelete="CASCADE")
    order_status_history_from_value: str | None = Field(default=None, max_length=20)
    order_status_history_to_value: str = Field(max_length=20)
    order_status_history_source: str = Field(max_length=20)
    order_status_history_note: str | None = Field(default=None, sa_type=Text)
    order_status_history_changed_by_key: UUID | None = Field(
        default=None, foreign_key="identity.account.account_key", ondelete="RESTRICT",
    )
    order_status_history_changed_time: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
