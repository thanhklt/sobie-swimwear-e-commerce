"""Schema đầu vào / đầu ra API của module shopping."""

from uuid import UUID

from pydantic import BaseModel, Field, StrictInt

from app.shared.web.query import StorefrontPageNumber


class AddCartItem(BaseModel):
    variant_key: UUID
    quantity: StrictInt = Field(gt=0, le=2_147_483_647)
    guest_quantity: StrictInt = Field(default=0, ge=0, le=2_147_483_647)


class GuestCartItem(BaseModel):
    variant_key: UUID
    quantity: StrictInt = Field(gt=0, le=2_147_483_647)


class GuestCartViewBody(BaseModel):
    items: list[GuestCartItem] = Field(max_length=100)


class WishlistPageQuery(BaseModel):
    page: StorefrontPageNumber = 1
