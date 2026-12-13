"""Schema đầu vào / đầu ra API của module shopping."""

import re
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, Field, StrictInt

from app.shared.web.query import StorefrontPageNumber


def _form_text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


# Trường form đọc như `form.get()` cũ: chuỗi giữ nguyên, file tải lên thành None.
FormText = Annotated[str | None, BeforeValidator(_form_text)]


# ---------------------------------------------------------------- đầu vào
class AddCartItem(BaseModel):
    variant_key: UUID
    quantity: StrictInt = Field(gt=0, le=2_147_483_647)
    guest_quantity: StrictInt = Field(default=0, ge=0, le=2_147_483_647)


class GuestCartItem(BaseModel):
    variant_key: UUID
    quantity: StrictInt = Field(gt=0, le=2_147_483_647)


class GuestCartViewBody(BaseModel):
    items: list[GuestCartItem] = Field(max_length=100)


class CartQtyBody(BaseModel):
    variant_key: UUID
    quantity: int = Field(ge=0, le=2_147_483_647)


class CartRemoveBody(BaseModel):
    variant_key: UUID


class CartMergeForm(BaseModel):
    """Form gộp giỏ khách: `merge_key` và các cặp `variant_key`, `quantity` lặp lại."""

    merge_key: list[FormText] = []
    variant_key: list[FormText] = []
    quantity: list[FormText] = []

    def parsed(self) -> tuple[UUID, dict[UUID, int]]:
        """Trả (merge_key, số lượng cộng dồn theo biến thể); dữ liệu sai ném ValueError."""
        [merge_key] = self.merge_key
        merge_key = UUID(str(merge_key))
        variants, quantities = self.variant_key, self.quantity
        if not variants or len(variants) != len(quantities):
            raise ValueError
        items: dict[UUID, int] = {}
        for variant, quantity in zip(variants, quantities):
            variant_key = UUID(str(variant))
            if not isinstance(quantity, str) or not re.fullmatch(r"[0-9]{1,10}", quantity):
                raise ValueError
            count = int(quantity)
            if not 0 < count <= 2_147_483_647:
                raise ValueError
            items[variant_key] = items.get(variant_key, 0) + count
        return merge_key, items


class WishlistPageQuery(BaseModel):
    page: StorefrontPageNumber = 1


class WishlistItemParams(BaseModel):
    product_id: str


# ---------------------------------------------------------------- đầu ra
class CartView(BaseModel):
    items: list[dict[str, Any]]
    cart_count: int
    subtotal: int
    original_subtotal: int
    product_discount: int


class CartItemAdded(BaseModel):
    quantity: int
    cart_count: int | None


class CartItemUpdated(BaseModel):
    cart_count: int
    quantity: int


class CartItemRejection(BaseModel):
    message: str
    available: int | None
    in_cart: int


class CartMergeLine(BaseModel):
    variant_key: str
    sku: str | None
    quantity: int
    added: int
    status: str


class CartMergeResult(BaseModel):
    items: list[CartMergeLine]


class WishlistView(BaseModel):
    items: list[dict[str, Any]]
    wishlist_count: int


class WishlistToggle(BaseModel):
    liked: bool
    wishlist_count: int
