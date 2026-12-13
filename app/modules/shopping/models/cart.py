"""Model lưu trữ giỏ hàng trong schema shopping."""

from uuid import UUID

from sqlalchemy import CHAR, CheckConstraint, UniqueConstraint, func, literal
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class Cart(SQLModel, table=True):
    __tablename__ = "cart"
    __table_args__ = {"schema": "shopping"}

    cart_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    cart_account_key: UUID = Field(
        unique=True, foreign_key="identity.account.account_key", ondelete="CASCADE",
    )


class CartItem(SQLModel, table=True):
    __tablename__ = "cart_item"
    __table_args__ = (
        UniqueConstraint("cart_item_cart_key", "cart_item_variant_key", name="cart_item_cart_variant_uq"),
        {"schema": "shopping"},
    )

    cart_item_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    cart_item_cart_key: UUID = Field(foreign_key="shopping.cart.cart_key", ondelete="CASCADE")
    cart_item_variant_key: UUID = Field(foreign_key="catalog.variant.variant_key", ondelete="CASCADE")
    cart_item_quantity: int = Field(
        sa_column_args=(CheckConstraint("cart_item_quantity > 0"),),
        sa_column_kwargs={"server_default": literal(1)},
    )


class CartMerge(SQLModel, table=True):
    __tablename__ = "cart_merge"
    __table_args__ = {"schema": "shopping"}

    cart_key: UUID = Field(primary_key=True, foreign_key="shopping.cart.cart_key", ondelete="CASCADE")
    merge_key: UUID = Field(primary_key=True)
    payload_hash: str = Field(sa_type=CHAR(64))
    result: dict = Field(sa_type=JSONB)
