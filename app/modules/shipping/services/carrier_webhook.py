"""Gửi sự kiện bàn giao/hủy đơn từ Sobie sang hệ thống vận chuyển GHTK qua HTTP."""

from __future__ import annotations

from typing import Any

import httpx

from app.config.settings import Config
from app.modules.shipping.errors import ShippingCarrierError


async def _post_to_carrier(
    url: str,
    *,
    payload: dict[str, Any] | None,
    token: str,
    timeout: float = 5.0,
) -> int:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            response = await client.post(url, json=payload, headers=headers)
    except httpx.RequestError as exc:
        raise ShippingCarrierError("Không thể kết nối hệ thống GHTK, vui lòng thử lại.") from exc
    return response.status_code


async def notify_order_handed_off(order_code: str) -> None:
    """Đẩy đơn vừa bàn giao (UC-40) sang hệ thống vận chuyển GHTK."""
    base_url = Config.SHIPPING_CARRIER_BASE_URL.strip().rstrip("/")
    if not base_url:
        return
    code = order_code.strip().upper()
    status_code = await _post_to_carrier(
        f"{base_url}/api/shipments",
        payload={"order_code": code},
        token=Config.SHIPPING_MOCK_TOKEN,
    )
    if status_code >= 400:
        raise ShippingCarrierError("Không thể gửi đơn bàn giao sang hệ thống GHTK, vui lòng thử lại.")


async def notify_order_cancelled(order_code: str) -> None:
    """Báo hủy vận đơn sang hệ thống vận chuyển GHTK khi hủy đơn Chờ lấy hàng (UC-22)."""
    base_url = Config.SHIPPING_CARRIER_BASE_URL.strip().rstrip("/")
    if not base_url:
        return
    code = order_code.strip().upper()
    status_code = await _post_to_carrier(
        f"{base_url}/api/shipments/{code}/cancel",
        payload=None,
        token=Config.SHIPPING_MOCK_TOKEN,
    )
    if status_code >= 400 and status_code != 404:
        raise ShippingCarrierError("Không thể đồng bộ hủy vận đơn sang hệ thống GHTK.")
