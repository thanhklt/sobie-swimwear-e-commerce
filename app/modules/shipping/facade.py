"""Cửa công khai của module shipping cho các module khác."""

from .errors import ShippingCarrierError as ShippingCarrierError
from .services import carrier_webhook


async def notify_order_handed_off(order_code: str) -> None:
    await carrier_webhook.notify_order_handed_off(order_code)


async def notify_order_cancelled(order_code: str) -> None:
    await carrier_webhook.notify_order_cancelled(order_code)
