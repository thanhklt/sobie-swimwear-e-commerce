"""HTTP client for the Sobie shipping endpoints."""

import httpx

_API = "/api/v1/internal/shipping"
_UNAVAILABLE = "Không thể kết nối hệ thống vận đơn. Hãy tải lại danh sách để kiểm tra trạng thái đơn."


class SobieError(Exception):
    def __init__(self, message: str, status_code: int, conflict: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.conflict = conflict


class SobieClient:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def list_orders(self, *, q: str, status: str) -> list[dict]:
        body = await self._request("GET", f"{_API}/orders", params={"q": q, "status": status})
        orders = body.get("orders")
        if not isinstance(orders, list):
            raise SobieError(_UNAVAILABLE, 503)
        return orders

    async def update_status(self, order_code: str, action: str) -> dict:
        return await self._request("POST", f"{_API}/status", json={"order_code": order_code, "action": action})

    async def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            response = await self.http.request(method, url, **kwargs)
            body = response.json()
        except (httpx.RequestError, ValueError) as exc:
            raise SobieError(_UNAVAILABLE, 503) from exc
        if not isinstance(body, dict):
            raise SobieError(_UNAVAILABLE, 503)
        if response.is_success:
            return body
        detail = body.get("detail")
        if response.status_code == 404 and isinstance(detail, str):
            raise SobieError(detail, 404)
        if response.status_code == 409 and isinstance(detail, dict) and isinstance(detail.get("error"), str):
            raise SobieError(detail["error"], 409, conflict=detail)
        if response.status_code == 422:
            raise SobieError("Mã đơn hoặc thao tác giao hàng không hợp lệ.", 422)
        raise SobieError(_UNAVAILABLE, 503)
