from contextlib import asynccontextmanager
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import sessions as identity_sessions
from app.database.dependencies import get_session_factory
from app.main import app
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.shopping.repository import carts as cart_repository
from app.modules.shopping.services import carts as service


GUEST_VIEW = "/api/v1/storefront/shopping/cart/guest-view"
ORIGIN = {"Origin": "https://testserver"}


@pytest.fixture
def cart(monkeypatch):
    @asynccontextmanager
    async def session_factory():
        yield object()

    small, medium, product_key, promotion_key = (uuid4() for _ in range(4))
    variants = {
        key: SimpleNamespace(
            variant_product_key=product_key,
            product_name="Đồ bơi",
            size_name=size,
            variant_sell_price=price,
            sellable=True,
            image_url="/static/images/cart.jpg",
        )
        for key, size, price in ((small, "S", 200_000), (medium, "M", 300_000))
    }
    stock = {small: 4, medium: 5}
    promotions = {product_key: {
        "promotion_key": promotion_key,
        "promotion_id": "KM-0001",
        "discount_percentage": Decimal("10"),
    }}

    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: session_factory)
    monkeypatch.setattr(service, "get_cart_variants", AsyncMock(
        side_effect=lambda db, keys: {key: variants[key] for key in keys if key in variants},
    ))
    monkeypatch.setattr(service.catalog, "get_stock", AsyncMock(return_value=stock))
    monkeypatch.setattr(promotion_repository, "read_promotions_for_products", AsyncMock(
        return_value=promotions,
    ))
    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", AsyncMock(return_value={small: 1, medium: 2}))
    return SimpleNamespace(
        small=small, medium=medium, product_key=product_key, variants=variants, stock=stock, promotions=promotions,
        items=[{"variant_key": str(small), "quantity": 1}, {"variant_key": str(medium), "quantity": 2}],
    )


# UC-18 AC-5, Main 4, 4a: mở lại giỏ vãng lai và hiển thị giá hiện hành.
def test_uc18_ac5_guest_cart_view_uses_current_product_promotion(cart):
    with TestClient(app, base_url=ORIGIN["Origin"]) as client:
        response = client.post(GUEST_VIEW, headers=ORIGIN, json={"items": cart.items})
        assert response.status_code == 200
        data = response.json()
        assert data["cart_count"] == 3
        assert data["subtotal"] == 720_000
        assert [(line["name"], line["size"], line["unit_price"], line["quantity"], line["line_total"])
                for line in data["items"]] == [
            ("Đồ bơi", "S", 180_000, 1, 180_000),
            ("Đồ bơi", "M", 270_000, 2, 540_000),
        ]
        assert data["items"][0]["image_url"] == "/static/images/cart.jpg"

        cart.promotions[cart.product_key]["discount_percentage"] = Decimal("20")
        response = client.post(GUEST_VIEW, headers=ORIGIN, json={"items": cart.items})
        assert response.status_code == 200
        data = response.json()
        assert [line["unit_price"] for line in data["items"]] == [160_000, 240_000]
        assert data["subtotal"] == 640_000


@pytest.mark.parametrize("signed_in", [False, True], ids=["guest", "customer"])
# UC-18 AC-7: giữ dòng hết hàng trong giỏ và loại khỏi tạm tính.
def test_uc18_ac7_out_of_stock_line_is_excluded(cart, monkeypatch, signed_in):
    cart.stock[cart.small] = 0
    customer = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=customer))
    with TestClient(app, base_url=ORIGIN["Origin"]) as client:
        if signed_in:
            client.cookies.set("storefront_session", "customer")
            response = client.get("/api/v1/storefront/shopping/cart")
        else:
            response = client.post(GUEST_VIEW, headers=ORIGIN, json={"items": cart.items})
    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["sellable"] is True
    assert data["items"][0]["in_stock"] is False
    assert data["items"][1]["in_stock"] is True
    assert data["cart_count"] == 2
    assert data["subtotal"] == 540_000


# UC-18 E2: vẫn hiển thị dòng ngừng bán trong giỏ, loại khỏi tạm tính.
def test_uc18_unavailable_line_is_excluded(cart):
    cart.variants[cart.small].sellable = False
    with TestClient(app, base_url=ORIGIN["Origin"]) as client:
        response = client.post(GUEST_VIEW, headers=ORIGIN, json={"items": cart.items})
    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["sellable"] is False
    assert data["items"][0]["in_stock"] is True
    assert data["cart_count"] == 2
    assert data["subtotal"] == 540_000
