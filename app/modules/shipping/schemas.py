"""Schema công khai tối giản cho trạng thái vận chuyển (UC-36, UC-40)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ShippingStatus = Literal["AWAITING_PICKUP", "SHIPPING"]
SimulatorDisplayStatus = Literal[
    "AWAITING_PICKUP", "SHIPPING", "DELIVERED", "DELIVERY_FAILED", "CANCELLED"
]
ShippingAction = Literal["received", "delivered", "failed"]


class ShippingActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: ShippingAction


class ShippingOrderView(BaseModel):
    model_config = ConfigDict(extra="ignore")
    order_code: str = Field(pattern=r"^[0-9A-HJKMNP-TV-Z]{8}$")
    status: ShippingStatus
    status_label: str


class ShippingStatusUpdateResult(BaseModel):
    """Payload trạng thái công khai khi cập nhật bất đồng bộ (chỉ mã đơn và trạng thái)."""

    order_code: str = Field(pattern=r"^[0-9A-HJKMNP-TV-Z]{8}$")
    status: SimulatorDisplayStatus
    status_label: str
    is_terminal: bool
