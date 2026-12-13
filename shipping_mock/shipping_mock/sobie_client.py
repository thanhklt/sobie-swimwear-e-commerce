"""HTTP webhook client gửi cập nhật trạng thái giao hàng từ GHTK về Sobie."""

import httpx

_WEBHOOK_PATH = "/api/v1/webhooks/shipping"
_UNAVAILABLE = "Không thể kết nối webhook Sobie. Vui lòng thử lại để đồng bộ trạng thái đơn."


class SobieError(Exception):
    def __init__(self, message: str, status_code: int, conflict: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.conflict = conflict


class SobieClient:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def update_status(self, order_code: str, action: str) -> dict:
        return await self._request(
            "POST",
            _WEBHOOK_PATH,
            json={"order_code": order_code, "action": action},
        )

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
