import json

import httpx
from fastapi.testclient import TestClient

from shipping_mock import store
from shipping_mock.main import app
from shipping_mock.router import _client, _db_path, _expected_token
from shipping_mock.sobie_client import SobieClient


def browser(monkeypatch, tmp_path, handler=None):
    db_file = tmp_path / "shipping_test.db"
    store.init_db(db_file)
    monkeypatch.setitem(app.dependency_overrides, _expected_token, lambda: "demo-test-token")
    monkeypatch.setitem(app.dependency_overrides, _db_path, lambda: db_file)

    if handler is not None:
        def upstream():
            return SobieClient(httpx.AsyncClient(
                base_url="http://sobie.test",
                headers={"Authorization": "Bearer demo-test-token"},
                transport=httpx.MockTransport(handler),
            ))
        monkeypatch.setitem(app.dependency_overrides, _client, upstream)
    return TestClient(app), db_file


def test_uc36_lists_order_codes_from_sqlite_and_serves_banner(monkeypatch, tmp_path):
    client, db_file = browser(monkeypatch, tmp_path)
    store.upsert_handed_off_shipment(db_file, "7K3M9Q2X")

    page = client.get("/?q=7K3M&status=AWAITING_PICKUP")
    assert page.status_code == 200
    assert page.headers["cache-control"] == "no-store"
    assert 'action="/orders/7K3M9Q2X/status"' in page.text
    assert 'name="action" value="received"' in page.text
    assert "0900000000" not in page.text
    assert client.get("/static/images/shipping-ghtk-banner.png").headers["content-type"] == "image/png"


def test_uc40_and_uc22_receive_and_cancel_shipment_endpoints(monkeypatch, tmp_path):
    client, _ = browser(monkeypatch, tmp_path)
    assert client.post("/api/shipments", json={"order_code": "7K3M9Q2X"}).status_code == 401
    headers = {"Authorization": "Bearer demo-test-token"}
    created = client.post("/api/shipments", json={"order_code": "7k3m9q2x"}, headers=headers)
    assert created.status_code == 201
    assert created.json()["shipment"] == {
        "order_code": "7K3M9Q2X",
        "status": "AWAITING_PICKUP",
        "status_label": "Chờ lấy hàng",
    }
    listed = client.get("/", headers={"Accept": "application/json"}).json()["orders"]
    assert [row["order_code"] for row in listed] == ["7K3M9Q2X"]

    assert client.post("/api/shipments/7K3M9Q2X/cancel").status_code == 401
    cancelled = client.post("/api/shipments/7K3M9Q2X/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert client.get("/", headers={"Accept": "application/json"}).json()["orders"] == []


def test_uc36_forwards_webhook_updates_sqlite_and_rejects_cross_origin(monkeypatch, tmp_path):
    def upstream(request):
        assert request.headers["authorization"] == "Bearer demo-test-token"
        assert request.url.path == "/api/v1/webhooks/shipping"
        assert json.loads(request.content) == {"order_code": "7K3M9Q2X", "action": "delivered"}
        return httpx.Response(200, json={
            "order_code": "7K3M9Q2X", "status": "DELIVERED", "status_label": "Giao thành công", "is_terminal": True,
        })

    client, db_file = browser(monkeypatch, tmp_path, upstream)
    store.apply_shipment_status(db_file, "7K3M9Q2X", "SHIPPING")

    path = "/orders/7K3M9Q2X/status"
    assert client.post(path, data={"action": "failed"}, headers={"Origin": "http://elsewhere.test"}).status_code == 403
    response = client.post(path, data={"action": "delivered"}, headers={
        "Origin": "http://testserver", "Accept": "application/json",
    })
    assert response.json()["order"]["is_terminal"] is True
    assert store.list_shipments(db_file) == []


def test_uc36_syncs_local_sqlite_on_409_conflict(monkeypatch, tmp_path):
    def upstream(request):
        assert request.url.path == "/api/v1/webhooks/shipping"
        return httpx.Response(409, json={
            "detail": {
                "error": "Đơn đang ở trạng thái Đã hủy, không thể thực hiện thao tác này.",
                "status": "CANCELLED",
                "status_label": "Đã hủy",
                "is_terminal": True,
            }
        })

    client, db_file = browser(monkeypatch, tmp_path, upstream)
    store.upsert_handed_off_shipment(db_file, "7K3M9Q2X")
    response = client.post("/orders/7K3M9Q2X/status", data={"action": "received"}, headers={
        "Origin": "http://testserver", "Accept": "application/json",
    })
    assert response.status_code == 409
    assert store.list_shipments(db_file) == []


def test_uc36_failed_filter_and_blank_filters(monkeypatch, tmp_path):
    client, db_file = browser(monkeypatch, tmp_path)
    store.apply_shipment_status(db_file, "7K3M9Q2X", "AWAITING_PICKUP")
    store.apply_shipment_status(db_file, "4HZP8W1N", "SHIPPING")
    store.apply_shipment_status(db_file, "6M3P9Q2X", "DELIVERY_FAILED")

    response = client.get("/?q=&status=", headers={"Accept": "application/json"})
    assert {row["order_code"] for row in response.json()["orders"]} == {"7K3M9Q2X", "4HZP8W1N", "6M3P9Q2X"}
    page = client.get("/?q=&status=DELIVERY_FAILED")
    assert 'value="DELIVERY_FAILED" selected' in page.text
    assert "Giao không thành công" in page.text
    assert "6M3P9Q2X" in page.text
    assert 'action="/orders/6M3P9Q2X/status"' not in page.text
    assert "7K3M9Q2X" not in page.text


def test_uc36_reports_connection_failure_without_resending(monkeypatch, tmp_path):
    attempts = []

    def upstream(request):
        attempts.append(request.method)
        raise httpx.ReadTimeout("Sobie unavailable", request=request)

    client, db_file = browser(monkeypatch, tmp_path, upstream)
    store.apply_shipment_status(db_file, "7K3M9Q2X", "SHIPPING")
    response = client.post("/orders/7K3M9Q2X/status", data={"action": "failed"}, headers={
        "Origin": "http://testserver", "Accept": "application/json",
    })
    assert response.status_code == 503
    assert response.json()["ok"] is False
    assert attempts == ["POST"]
    # Thất bại khi gửi webhook thì GHTK vẫn giữ nguyên trạng thái cũ để thử lại.
    assert store.list_shipments(db_file)[0]["status"] == "SHIPPING"
