"""Model lưu trữ cho các bảng phân loại của catalog."""

from uuid import UUID

from sqlalchemy import CheckConstraint, Index, SmallInteger, func, text
from sqlmodel import Field, SQLModel


class Category(SQLModel, table=True):
    __tablename__ = "category"
    __table_args__ = (
        CheckConstraint("category_size_type IN ('APPAREL', 'SHOES', 'FREE')"),
        {"schema": "catalog"},
    )

    category_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    category_name: str = Field(max_length=255, unique=True)
    category_size_type: str = Field(max_length=20)


class Collection(SQLModel, table=True):
    __tablename__ = "collection"
    __table_args__ = (
        CheckConstraint("collection_home_order_no BETWEEN 1 AND 5", name="collection_home_order_no_ck"),
        Index(
            "collection_home_order_no_uq",
            "collection_home_order_no",
            unique=True,
            postgresql_where=text("collection_home_order_no IS NOT NULL"),
        ),
        {"schema": "catalog"},
    )

    collection_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    collection_name: str = Field(max_length=255, unique=True)
    collection_banner_image_url: str = Field(max_length=500, nullable=False)
    collection_banner_description: str | None = Field(default=None, max_length=300)
    collection_home_order_no: int | None = Field(default=None, sa_type=SmallInteger)


class Gender(SQLModel, table=True):
    __tablename__ = "gender"
    __table_args__ = {"schema": "catalog"}

    gender_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    gender_name: str = Field(max_length=50, unique=True)


class Size(SQLModel, table=True):
    __tablename__ = "size"
    __table_args__ = {"schema": "catalog"}

    size_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    size_name: str = Field(max_length=50, unique=True)
