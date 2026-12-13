from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import accounts as identity_accounts
from app.modules.identity.services import sessions as identity_sessions
from app.database.dependencies import get_session_factory
from app.main import app
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering.repository import orders as order_repository


ORDERS = "/account/orders"


@pytest.fixture
def customer_browser(monkeypatch):
    @asynccontextmanager
    async def sessions():
        yield object()

    actor = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: sessions)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=actor))
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value=None))
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as browser:
        browser.cookies.set("storefront_session", "customer")
        yield browser


@pytest.mark.parametrize(("page", "current", "number_of_orders"), [("invalid", 1, 10), ("999", 2, 1)])
# UC-21 AC-1: Danh sách đơn của khách
def test_uc21_ac1_filtered_orders_page_shows_payment(customer_browser, monkeypatch, page, current, number_of_orders):
    now = datetime(2026, 12, 5, tzinfo=UTC)
    rows = [{
        "order_code": f"{index:08}", "order_created_date": now - timedelta(hours=index),
        "order_status": "DELIVERY_FAILED", "order_payment_status": "PAID",
        "order_total_price": 500_000, "payment_name": "QR",
    } for index in range(11)]

    async def list_rows(db, account_key, *, statuses, limit, offset, q, matching_variant_keys, created_since):
        assert statuses == ("DELIVERY_FAILED",) and limit == 10 and offset == (current - 1) * 10
        assert not q and not matching_variant_keys and created_since is None
        return rows[offset:offset + limit]

    monkeypatch.setattr(order_repository, "read_order_counts_for_account", AsyncMock(return_value={"DELIVERY_FAILED": 11, "SHIPPING": 2}))
    monkeypatch.setattr(order_repository, "read_orders_for_account", list_rows)
    monkeypatch.setattr(order_repository, "read_order_details_for_account", AsyncMock(return_value={}))
    response = customer_browser.get(ORDERS, params={"status": "DELIVERY_FAILED", "page": page})
    assert response.status_code == 200
    assert response.context["page"] == current
    assert response.context["total_count"] == sum(response.context["counts"].values()) == 13
    assert response.text.count('class="order-card"') == number_of_orders
    assert "status=CONFIRMED" in response.text and "Đã xác nhận" in response.text
    assert "status=AWAITING_PICKUP" in response.text and "Chờ lấy hàng" in response.text
    assert "Giao không thành công" in response.text
    assert "Chuyển khoản QR" in response.text and "Đã thanh toán" in response.text
    assert "status=DELIVERY_FAILED&amp;page=" in response.text


# UC-21 AC-3: Trạng thái cập nhật khi giao hàng
def test_uc21_ac3_detail_shows_failed_delivery_timeline(customer_browser, monkeypatch):
    code = "8XYZ2345"
    now = datetime(2026, 12, 5, tzinfo=UTC)
    monkeypatch.setattr(order_repository, "read_a_order_for_account", AsyncMock(return_value={
        "order_key": uuid4(), "order_code": code, "order_status": "DELIVERY_FAILED", "payment_name": "COD",
        "order_payment_status": "UNPAID", "order_created_date": now - timedelta(days=1),
        "order_total_price": 12_000, "order_shipping_fee": 12_000, "order_discount_amount": 0,
        "order_customer_house_number": "1", "order_customer_ward": "A", "order_customer_city": "B",
    }))
    monkeypatch.setattr(order_repository, "read_order_details", AsyncMock(return_value=[]))
    monkeypatch.setattr(order_repository, "read_order_status_histories", AsyncMock(return_value=[{
        "order_status_history_to_value": "DELIVERY_FAILED", "order_status_history_changed_time": now,
    }]))
    response = customer_browser.get(f"{ORDERS}/{code}")
    assert response.status_code == 200
    timeline = response.context["order"]["timeline"]
    assert [step["code"] for step in timeline if step["done"]] == ["PENDING", "CONFIRMED", "SHIPPING"]
    assert timeline[-1]["code"] == "DELIVERY_FAILED" and timeline[-1]["current"]
    assert timeline[-1]["time_label"] == "07:00 - 05/12"
    assert "Giao không thành công" in response.text
