"""Schema công khai tối giản cho trạng thái vận chuyển (UC-36, UC-40)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


ShippingStatus = Literal["AWAITING_PICKUP", "SHIPPING", "DELIVERY_FAILED"]
SimulatorDisplayStatus = Literal[
    "AWAITING_PICKUP", "SHIPPING", "DELIVERED", "DELIVERY_FAILED", "CANCELLED"
]
ShippingAction = Literal["received", "delivered", "failed"]
OrderCode = Annotated[str, StringConstraints(pattern=r"^[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{8}$")]


class SimulatorOrdersQuery(BaseModel):
    q: str | None = None
    status: str | None = None


class ShippingActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_code: OrderCode
    action: ShippingAction


class ShippingOrderView(BaseModel):
    model_config = ConfigDict(extra="ignore")
    order_code: str = Field(pattern=r"^[0-9A-HJKMNP-TV-Z]{8}$")
    status: ShippingStatus
    status_label: str


class ShippingOrderList(BaseModel):
    orders: list[ShippingOrderView]


class ShippingStatusUpdateResult(BaseModel):
    """Payload trạng thái công khai khi cập nhật bất đồng bộ (chỉ mã đơn và trạng thái)."""

    order_code: str = Field(pattern=r"^[0-9A-HJKMNP-TV-Z]{8}$")
    status: SimulatorDisplayStatus
    status_label: str
    is_terminal: bool
