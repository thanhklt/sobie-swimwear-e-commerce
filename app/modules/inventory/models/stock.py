from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, func, literal
from sqlmodel import Field, SQLModel


class Stock(SQLModel, table=True):
    __tablename__ = "stock"
    __table_args__ = (
        CheckConstraint("stock_quantity >= 0"),
        CheckConstraint("stock_cost_price >= 0"),
        {"schema": "inventory"},
    )

    stock_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    stock_variant_key: UUID = Field(foreign_key="catalog.variant.variant_key", unique=True, ondelete="RESTRICT")
    stock_quantity: int = Field(sa_column_kwargs={"server_default": literal(0)})
    stock_cost_price: Decimal = Field(
        max_digits=12, decimal_places=0, sa_column_kwargs={"server_default": literal(0)},
    )
