"""Model lưu trữ danh sách yêu thích trong schema shopping."""

from uuid import UUID

from sqlalchemy import BigInteger, Column, Identity, Index, UniqueConstraint, func
from sqlmodel import Field, SQLModel


class Wishlist(SQLModel, table=True):
    __tablename__ = "wishlist"
    __table_args__ = {"schema": "shopping"}

    wishlist_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    wishlist_account_key: UUID = Field(
        unique=True, foreign_key="identity.account.account_key", ondelete="CASCADE",
    )


class WishlistItem(SQLModel, table=True):
    __tablename__ = "wishlist_item"
    __table_args__ = (
        UniqueConstraint("wishlist_item_wishlist_key", "wishlist_item_product_key",
                         name="wishlist_item_wishlist_product_uq"),
        {"schema": "shopping"},
    )

    wishlist_item_key: UUID | None = Field(
        default=None, primary_key=True, sa_column_kwargs={"server_default": func.gen_random_uuid()},
    )
    wishlist_item_wishlist_key: UUID = Field(
        foreign_key="shopping.wishlist.wishlist_key", ondelete="CASCADE",
    )
    wishlist_item_product_key: UUID = Field(
        foreign_key="catalog.product.product_key", ondelete="CASCADE",
    )
    wishlist_item_added_order: int | None = Field(
        default=None, sa_column=Column(BigInteger, Identity(always=True), nullable=False),
    )


Index(
    "wishlist_item_added_order_idx",
    WishlistItem.wishlist_item_wishlist_key,
    WishlistItem.wishlist_item_added_order.desc(),
)
