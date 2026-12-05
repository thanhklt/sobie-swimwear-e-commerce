"""Model lưu trữ đơn, phương thức thanh toán và lịch sử trạng thái."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index, Text, UniqueConstraint, func, literal
from sqlmodel import Field, SQLModel


_ORDER_STATUSES = "'PENDING', 'CONFIRMED', 'AWAITING_PICKUP', 'SHIPPING', 'DELIVERED', 'DELIVERY_FAILED', 'CANCELLED'"


class Payment(SQLModel, table=True):
    __tablename__ = "payment"
    __table_args__ = {"schema": "ordering"}

    payment_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    payment_name: str = Field(
        max_length=100, unique=True,
        sa_column_args=(CheckConstraint("payment_name IN ('COD', 'QR')"),),
    )


class Order(SQLModel, table=True):
    __tablename__ = "order"
    __table_args__ = (
        CheckConstraint(
            "order_order_promotion_key IS NULL OR order_code_promotion_key IS NULL",
            name="order_one_promotion_ck",
        ),
        Index("order_account_created_idx", "order_account_key", "order_created_date"),
        Index("order_status_created_idx", "order_status", "order_created_date"),
        {"schema": "ordering"},
    )

    order_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    order_code: str = Field(
        max_length=8, unique=True,
        sa_column_args=(CheckConstraint("order_code ~ '^[0-9A-HJKMNP-TV-Z]{8}$'"),),
    )
    order_account_key: UUID = Field(foreign_key="identity.account.account_key", ondelete="RESTRICT")
    order_payment_key: UUID = Field(foreign_key="ordering.payment.payment_key", ondelete="RESTRICT")
    order_order_promotion_key: UUID | None = Field(
        default=None, foreign_key="promotion.order_promotion.promotion_key", ondelete="RESTRICT",
    )
    order_code_promotion_key: UUID | None = Field(
        default=None, foreign_key="promotion.code_promotion.promotion_key", ondelete="RESTRICT",
    )
    order_customer_name: str = Field(max_length=255)
    order_customer_phone_number: str = Field(max_length=20)
    order_customer_house_number: str = Field(max_length=255)
    order_customer_ward: str = Field(max_length=100)
    order_customer_city: str = Field(max_length=255)
    order_discount_amount: Decimal = Field(
        max_digits=12, decimal_places=0, sa_column_kwargs={"server_default": literal(0)},
        sa_column_args=(CheckConstraint("order_discount_amount >= 0"),),
    )
    order_shipping_fee: Decimal = Field(
        max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("order_shipping_fee >= 0"),),
    )
    order_total_price: Decimal = Field(
        max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("order_total_price >= 0"),),
    )
    order_payment_status: str = Field(
        max_length=20, sa_column_kwargs={"server_default": "UNPAID"},
        sa_column_args=(CheckConstraint("order_payment_status IN ('UNPAID', 'PAID')"),),
    )
    order_status: str = Field(
        max_length=20, sa_column_kwargs={"server_default": "PENDING"},
        sa_column_args=(CheckConstraint(f"order_status IN ({_ORDER_STATUSES})"),),
    )
    order_created_date: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
    order_updated_date: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )


class OrderDetail(SQLModel, table=True):
    __tablename__ = "order_detail"
    __table_args__ = (
        UniqueConstraint("order_detail_order_key", "order_detail_variant_key", name="order_detail_order_variant_uq"),
        {"schema": "ordering"},
    )

    order_detail_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    order_detail_order_key: UUID = Field(foreign_key="ordering.order.order_key", ondelete="CASCADE")
    order_detail_variant_key: UUID = Field(foreign_key="catalog.variant.variant_key", ondelete="RESTRICT")
    order_detail_quantity: int = Field(sa_column_args=(CheckConstraint("order_detail_quantity > 0"),))
    order_detail_unit_price: Decimal = Field(
        max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("order_detail_unit_price >= 0"),),
    )
    order_detail_product_promotion_key: UUID | None = Field(
        default=None, foreign_key="promotion.product_promotion.promotion_key", ondelete="RESTRICT",
    )
    order_detail_net_amount: Decimal = Field(
        max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("order_detail_net_amount >= 0"),),
    )
    order_detail_cost_price: Decimal = Field(
        max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("order_detail_cost_price >= 0"),),
    )


class OrderStatusHistory(SQLModel, table=True):
    __tablename__ = "order_status_history"
    __table_args__ = (
        Index(
            "order_status_history_order_time_idx",
            "order_status_history_order_key",
            "order_status_history_changed_time",
        ),
        {"schema": "ordering"},
    )

    order_status_history_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    order_status_history_order_key: UUID = Field(foreign_key="ordering.order.order_key", ondelete="CASCADE")
    order_status_history_from_value: str | None = Field(
        default=None, max_length=20,
        sa_column_args=(CheckConstraint(f"order_status_history_from_value IN ({_ORDER_STATUSES})"),),
    )
    order_status_history_to_value: str = Field(
        max_length=20,
        sa_column_args=(CheckConstraint(f"order_status_history_to_value IN ({_ORDER_STATUSES})"),),
    )
    order_status_history_source: str = Field(
        max_length=20,
        sa_column_args=(CheckConstraint(
            "order_status_history_source IN ('CUSTOMER', 'EMPLOYEE', 'SYSTEM', 'SHIPPING_SIMULATOR')",
        ),),
    )
    order_status_history_note: str | None = Field(default=None, sa_type=Text)
    order_status_history_changed_by_key: UUID | None = Field(
        default=None, foreign_key="identity.account.account_key", ondelete="RESTRICT",
    )
    order_status_history_changed_time: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
