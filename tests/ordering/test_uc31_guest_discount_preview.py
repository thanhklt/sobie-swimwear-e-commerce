from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import sessions as identity_sessions
from app.database.dependencies import get_session_factory
from app.main import app
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.ordering.services import checkout
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.shopping.services import carts as shopping


PREVIEW = "/api/v1/storefront/ordering/discount-preview"
ORIGIN = "https://testserver"


@pytest.mark.parametrize("code, discount, notice", [
    pytest.param("SUMMER10", 50_000, None, id="ac2-valid-voucher"),
    pytest.param("ABC", 30_000, "Voucher không hợp lệ.", id="ac7-unknown-voucher"),
])
# UC-31 AC-2, AC-7: xem trước voucher trong ngăn giỏ cho cả hai loại khách.
def test_uc31_guest_discount_matches_customer(monkeypatch, code, discount, notice):
    @asynccontextmanager
    async def session_factory():
        yield object()

    customer = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    key = uuid4()
    lines = [
        {"variant_key": str(key), "sellable": True, "in_stock": True, "available": 2, "quantity": 2,
         "original_unit_price": 300_000, "line_total": 500_000},
        {"sellable": True, "in_stock": False, "available": 0, "quantity": 1, "line_total": 100_000},
        {"sellable": False, "in_stock": True, "quantity": 1, "line_total": 100_000},
    ]
    profile = AsyncMock(return_value=None)
    guest_cart = AsyncMock(return_value=lines)
    customer_cart = AsyncMock(return_value=lines)
    now = datetime.now(UTC)
    voucher = {
        "promotion_key": uuid4(), "promotion_id": "KM-0002", "code": "SUMMER10",
        "discount_percentage": Decimal("10"), "promotion_status": "ENABLED",
        "promotion_start_date": now - timedelta(days=1), "promotion_end_date": now + timedelta(days=1),
        "promotion_used_amount": 0, "promotion_quantity": 10, "threshold_price": 500_000,
    }
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: session_factory)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=customer))
    monkeypatch.setattr(shopping, "_cart_lines", guest_cart)
    monkeypatch.setattr(shopping, "get_checkout_items", customer_cart)
    monkeypatch.setattr(checkout.identity_service, "account_checkout_profile", profile)
    monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", AsyncMock(
        return_value=[{"promotion_key": uuid4(), "promotion_id": "KM-0001", "discount_percentage": Decimal("6")}],
    ))
    monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", AsyncMock(
        return_value=voucher if code == "SUMMER10" else None,
    ))
    with TestClient(app, base_url=ORIGIN) as client:
        form = urlencode([
            ("voucher_code", code), ("variant_key", str(key)), ("quantity", 2),
        ])
        guest = client.post(PREVIEW, content=form, headers={
            "Origin": ORIGIN, "Content-Type": "application/x-www-form-urlencoded",
        })
        profile.assert_not_awaited()
        assert guest_cart.await_args.args[1] == {key: 2}
        client.cookies.set("storefront_session", "customer")
        signed_in = client.post(PREVIEW, data={"voucher_code": code}, headers={"Origin": ORIGIN})
        assert customer_cart.await_args.args[1] == customer.account_key

    assert guest.status_code == signed_in.status_code == 200
    quote = guest.json()
    assert quote == signed_in.json()
    assert quote["subtotal"] == 500_000
    assert quote["original_subtotal"] == 600_000
    assert quote["product_discount"] == 100_000
    assert quote["cart_count"] == 2
    assert quote["discount_amount"] == discount
    assert quote["discount_notice"] == notice
    assert quote["selected_source"] == ("CODE" if notice is None else "ORDER")
    assert quote["total_price"] == 500_000 - discount + quote["shipping_fee"]
