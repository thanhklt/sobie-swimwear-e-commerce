"""Model lưu trữ cho sản phẩm, biến thể và ảnh của catalog."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Index, Text, UniqueConstraint, func, literal
from sqlmodel import Field, SQLModel


class Product(SQLModel, table=True):
    __tablename__ = "product"
    __table_args__ = {"schema": "catalog"}

    product_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    product_id: str = Field(
        max_length=10, unique=True,
        sa_column_args=(CheckConstraint("product_id ~ '^SP-[0-9]{4}$'"),),
    )
    product_name: str = Field(max_length=255)
    product_description: str | None = Field(default=None, sa_type=Text)
    product_total_score_review: Decimal = Field(
        max_digits=3, decimal_places=2, sa_column_kwargs={"server_default": literal(0)},
    )
    product_status: str = Field(
        max_length=20, sa_column_kwargs={"server_default": "INACTIVE"},
        sa_column_args=(CheckConstraint("product_status IN ('ACTIVE', 'INACTIVE')"),),
    )
    product_created_at: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
    product_updated_at: datetime = Field(
        sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now()},
    )
    product_gender_key: UUID = Field(foreign_key="catalog.gender.gender_key", ondelete="RESTRICT")


class ProductCategory(SQLModel, table=True):
    __tablename__ = "product_category"
    __table_args__ = {"schema": "catalog"}

    product_category_product_key: UUID = Field(
        primary_key=True, foreign_key="catalog.product.product_key", ondelete="CASCADE",
    )
    product_category_category_key: UUID = Field(
        primary_key=True, foreign_key="catalog.category.category_key", ondelete="CASCADE",
    )


class ProductCollection(SQLModel, table=True):
    __tablename__ = "product_collection"
    __table_args__ = {"schema": "catalog"}

    product_collection_product_key: UUID = Field(
        primary_key=True, foreign_key="catalog.product.product_key", ondelete="CASCADE",
    )
    product_collection_collection_key: UUID = Field(
        primary_key=True, foreign_key="catalog.collection.collection_key", ondelete="CASCADE",
    )


class Variant(SQLModel, table=True):
    __tablename__ = "variant"
    __table_args__ = {"schema": "catalog"}

    variant_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    variant_id: str = Field(
        max_length=60, unique=True,
        sa_column_args=(CheckConstraint("variant_id ~ '^SP-[0-9]{4}-[A-Z0-9]+$'"),),
    )
    variant_product_key: UUID = Field(foreign_key="catalog.product.product_key", ondelete="RESTRICT")
    variant_size_key: UUID = Field(foreign_key="catalog.size.size_key", ondelete="RESTRICT")
    variant_sell_price: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=0,
        sa_column_args=(CheckConstraint("variant_sell_price > 0"),),
    )
    variant_quantity: int = Field(
        default=0, sa_column_kwargs={"server_default": literal(0)},
        sa_column_args=(CheckConstraint("variant_quantity >= 0"),),
    )
    variant_cost_price: Decimal = Field(
        default=Decimal("0"), max_digits=12, decimal_places=0,
        sa_column_kwargs={"server_default": literal(0)},
        sa_column_args=(CheckConstraint("variant_cost_price >= 0"),),
    )
    variant_status: str = Field(
        max_length=20, sa_column_kwargs={"server_default": "ACTIVE"},
        sa_column_args=(CheckConstraint("variant_status IN ('ACTIVE', 'INACTIVE')"),),
    )


class Gallery(SQLModel, table=True):
    __tablename__ = "gallery"
    __table_args__ = {"schema": "catalog"}

    gallery_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    gallery_product_key: UUID = Field(foreign_key="catalog.product.product_key", ondelete="CASCADE")
    gallery_order_no: int
    gallery_url: str = Field(max_length=500)


Index("product_category_category_idx", ProductCategory.product_category_category_key)
Index("product_collection_collection_idx", ProductCollection.product_collection_collection_key)
Variant.__table__.append_constraint(
    UniqueConstraint("variant_product_key", "variant_size_key", name="variant_product_size_uq"),
)
Gallery.__table__.append_constraint(
    UniqueConstraint("gallery_product_key", "gallery_order_no", name="gallery_product_order_uq"),
)
