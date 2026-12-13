import json

import httpx
from fastapi.testclient import TestClient

from shipping_mock.main import app
from shipping_mock.router import _client
from shipping_mock.sobie_client import SobieClient


def browser(monkeypatch, handler):
    def upstream():
        return SobieClient(httpx.AsyncClient(
            base_url="http://sobie.test",
            headers={"Authorization": "Bearer demo-test-token"},
            transport=httpx.MockTransport(handler),
        ))

    monkeypatch.setitem(app.dependency_overrides, _client, upstream)
    return TestClient(app)


def test_uc36_lists_order_codes_and_serves_banner(monkeypatch):
    def upstream(request):
        assert request.url.path == "/api/v1/internal/shipping/orders"
        assert request.url.params["q"] == "7K3M"
        assert request.url.params["status"] == "AWAITING_PICKUP"
        return httpx.Response(200, json={"orders": [{
            "order_code": "7K3M9Q2X", "status": "AWAITING_PICKUP", "status_label": "Chờ lấy hàng",
        }]})

    client = browser(monkeypatch, upstream)
    page = client.get("/?q=7K3M&status=AWAITING_PICKUP")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert 'action="/orders/7K3M9Q2X/status"' in page.text
    assert 'name="action" value="received"' in page.text
    assert "0900000000" not in page.text
    assert client.get("/static/images/shipping-ghtk-banner.png").headers["content-type"] == "image/png"


def test_uc36_forwards_status_and_rejects_cross_origin(monkeypatch):
    def upstream(request):
        assert request.headers["authorization"] == "Bearer demo-test-token"
        assert request.url.path == "/api/v1/internal/shipping/status"
        assert json.loads(request.content) == {"order_code": "7K3M9Q2X", "action": "delivered"}
        return httpx.Response(200, json={
            "order_code": "7K3M9Q2X", "status": "DELIVERED", "status_label": "Giao thành công", "is_terminal": True,
        })

    client = browser(monkeypatch, upstream)
    path = "/orders/7K3M9Q2X/status"
    assert client.post(path, data={"action": "failed"}, headers={"Origin": "http://elsewhere.test"}).status_code == 403
    response = client.post(path, data={"action": "delivered"}, headers={
        "Origin": "http://testserver", "Accept": "application/json",
    })
    assert response.json()["order"]["is_terminal"] is True


def test_uc36_failed_filter_and_blank_filters(monkeypatch):
    orders = [
        {"order_code": "7K3M9Q2X", "status": "AWAITING_PICKUP", "status_label": "Chờ lấy hàng"},
        {"order_code": "4HZP8W1N", "status": "SHIPPING", "status_label": "Đang giao"},
        {"order_code": "6M3P9Q2X", "status": "DELIVERY_FAILED", "status_label": "Giao không thành công"},
    ]

    def upstream(request):
        assert request.url.params["q"] == ""
        status = request.url.params["status"]
        return httpx.Response(200, json={
            "orders": [order for order in orders if not status or order["status"] == status],
        })

    client = browser(monkeypatch, upstream)
    response = client.get("/?q=&status=", headers={"Accept": "application/json"})
    assert response.json()["orders"] == orders
    page = client.get("/?q=&status=DELIVERY_FAILED")
    assert 'value="DELIVERY_FAILED" selected' in page.text
    assert "Giao không thành công" in page.text
    assert "6M3P9Q2X" in page.text
    assert 'action="/orders/6M3P9Q2X/status"' not in page.text
    assert "7K3M9Q2X" not in page.text


def test_uc36_reports_connection_failure_without_resending(monkeypatch):
    attempts = []

    def upstream(request):
        attempts.append(request.method)
        raise httpx.ReadTimeout("Sobie unavailable", request=request)

    client = browser(monkeypatch, upstream)
    response = client.post("/orders/7K3M9Q2X/status", data={"action": "failed"}, headers={
        "Origin": "http://testserver", "Accept": "application/json",
    })
    assert response.status_code == 503
    assert response.json()["ok"] is False
    assert attempts == ["POST"]
