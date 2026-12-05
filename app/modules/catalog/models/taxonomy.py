"""Model lưu trữ cho các bảng phân loại của catalog."""

from uuid import UUID

from sqlalchemy import func
from sqlmodel import Field, SQLModel


class Category(SQLModel, table=True):
    __tablename__ = "category"
    __table_args__ = {"schema": "catalog"}

    category_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    category_name: str = Field(max_length=255, unique=True)


class Collection(SQLModel, table=True):
    __tablename__ = "collection"
    __table_args__ = {"schema": "catalog"}

    collection_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    collection_name: str = Field(max_length=255, unique=True)
    collection_banner_image_url: str | None = Field(default=None, max_length=500)
    collection_banner_description: str | None = Field(default=None, max_length=300)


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
