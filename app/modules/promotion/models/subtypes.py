"""Model lưu trữ các bảng con của schema promotion — khớp infra/postgres/init.sql."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint
from sqlmodel import Field, SQLModel


class ProductPromotion(SQLModel, table=True):
    __tablename__ = "product_promotion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["promotion_key", "product_promotion_status"],
            ["promotion.promotion.promotion_key", "promotion.promotion.promotion_status"],
            name="product_promotion_parent_status_fk",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        {"schema": "promotion"},
    )

    promotion_key: UUID = Field(primary_key=True)
    product_promotion_product_key: UUID = Field(
        foreign_key="catalog.product.product_key",
        ondelete="RESTRICT",
    )
    product_promotion_discount_percentage: Decimal = Field(
        max_digits=5,
        decimal_places=2,
        sa_column_args=(
            CheckConstraint(
                "product_promotion_discount_percentage > 0 AND product_promotion_discount_percentage < 100"
            ),
        ),
    )
    product_promotion_status: str = Field(
        default="ENABLED",
        max_length=20,
        sa_column_kwargs={"server_default": "ENABLED"},
    )


class OrderPromotion(SQLModel, table=True):
    __tablename__ = "order_promotion"
    __table_args__ = {"schema": "promotion"}

    promotion_key: UUID = Field(
        primary_key=True,
        foreign_key="promotion.promotion.promotion_key",
        ondelete="CASCADE",
    )
    order_promotion_discount_percentage: Decimal = Field(
        max_digits=5,
        decimal_places=2,
        sa_column_args=(
            CheckConstraint(
                "order_promotion_discount_percentage > 0 AND order_promotion_discount_percentage < 100"
            ),
        ),
    )
    order_promotion_thresh_price: Decimal = Field(
        max_digits=12,
        decimal_places=0,
        sa_column_args=(CheckConstraint("order_promotion_thresh_price >= 0"),),
    )


class CodePromotion(SQLModel, table=True):
    __tablename__ = "code_promotion"
    __table_args__ = {"schema": "promotion"}

    promotion_key: UUID = Field(
        primary_key=True,
        foreign_key="promotion.promotion.promotion_key",
        ondelete="CASCADE",
    )
    code_promotion_code: str = Field(max_length=50, unique=True)
    code_promotion_discount_percentage: Decimal = Field(
        max_digits=5,
        decimal_places=2,
        sa_column_args=(
            CheckConstraint(
                "code_promotion_discount_percentage > 0 AND code_promotion_discount_percentage < 100"
            ),
        ),
    )
    code_promotion_thresh_price: Decimal = Field(
        max_digits=12,
        decimal_places=0,
        sa_column_args=(CheckConstraint("code_promotion_thresh_price >= 0"),),
    )
