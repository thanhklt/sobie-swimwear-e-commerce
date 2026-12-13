"""Schema webhook hai chiều giữa Sobie và hệ thống vận chuyển GHTK (UC-36, UC-40)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


ShippingDisplayStatus = Literal[
    "AWAITING_PICKUP", "SHIPPING", "DELIVERED", "DELIVERY_FAILED", "CANCELLED"
]
ShippingAction = Literal["received", "delivered", "failed"]
OrderCode = Annotated[str, StringConstraints(pattern=r"^[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{8}$")]


class ShippingActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_code: OrderCode
    action: ShippingAction


class ShippingStatusUpdateResult(BaseModel):
    """Payload phản hồi webhook trạng thái công khai (chỉ mã đơn và trạng thái)."""

    order_code: str = Field(pattern=r"^[0-9A-HJKMNP-TV-Z]{8}$")
    status: ShippingDisplayStatus
    status_label: str
    is_terminal: bool
