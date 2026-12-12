"""Kiểm tra các tiêu chí UC-19 ở tầng nghiệp vụ, với dữ liệu giả lập."""

import asyncio
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.config.settings import Config
from app.database.dependencies import get_session_factory
from app.modules.ordering import errors
from app.modules.ordering.services import checkout as checkout_service
from app.modules.ordering.services import customer_orders
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services import discounts as promotion_service
from app.modules.shopping.repository import carts as cart_repository
from app.modules.shopping.services import carts as shopping_service


_ACCOUNT_KEY = "customer-key"
_VARIANT_KEY = "variant-key"
_PRODUCT_KEY = "product-key"
_SHIPPING = {
    "name": "Khách đặt COD",
    "phone": "0900000000",
    "house_number": "1 Đường A",
    "ward": "Phường A",
    "city": "Thành phố Hồ Chí Minh",
}


@pytest.fixture
def checkout(monkeypatch):
    catalog = checkout_service.catalog_facade
    order_repository = checkout_service.order_repository
    transaction_outcomes = []

    @asynccontextmanager
    async def begin():
        try:
            yield
        except Exception:
            transaction_outcomes.append("rollback")
            raise
        else:
            transaction_outcomes.append("commit")

    db = SimpleNamespace(begin=begin)

    @asynccontextmanager
    async def session_factory():
        yield db

    variant = SimpleNamespace(
        variant_product_key=_PRODUCT_KEY,
        variant_sell_price=500_000,
        product_name="Đồ bơi",
        size_name="M",
        sellable=True,
    )
    cart_variants = AsyncMock(return_value={_VARIANT_KEY: variant})
    monkeypatch.setattr(checkout_service, "STORE_SHIPPING_FEE", 12_000)
    monkeypatch.setattr(checkout_service, "get_cart_variants", cart_variants)
    monkeypatch.setattr(shopping_service, "get_cart_variants", cart_variants)
    monkeypatch.setattr(shopping_service.catalog, "get_stock", AsyncMock(return_value={_VARIANT_KEY: 1}))
    monkeypatch.setattr(cart_repository, "read_a_cart_for_update", AsyncMock(return_value="cart-key"))
    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", AsyncMock(return_value={_VARIANT_KEY: 1}))
    monkeypatch.setattr(shopping_service, "remove_ordered_variants", AsyncMock())
    monkeypatch.setattr(checkout_service.identity_service, "account_checkout_profile", AsyncMock(return_value=_SHIPPING))
    monkeypatch.setattr(catalog, "lock_stock", AsyncMock(return_value={_VARIANT_KEY: {"quantity": 1}}))
    monkeypatch.setattr(catalog, "get_cost_price", AsyncMock(return_value=200_000))
    deduct = AsyncMock()
    monkeypatch.setattr(catalog, "deduct_stock", deduct)

    order = {"order_key": "new-order-key", "order_code": "8XYZ2345"}
    create_order = AsyncMock(return_value=order)
    add_detail = AsyncMock()
    monkeypatch.setattr(order_repository, "read_a_payment_key_by_name", AsyncMock(return_value="cod-key"))
    monkeypatch.setattr(order_repository, "read_a_order_code_exists", AsyncMock(return_value=False))
    monkeypatch.setattr(checkout_service, "_new_order_code", lambda: order["order_code"])
    monkeypatch.setattr(order_repository, "create_a_order", create_order)
    monkeypatch.setattr(order_repository, "create_a_order_detail", add_detail)
    monkeypatch.setattr(order_repository, "create_a_order_status_history", AsyncMock())

    order_promotion = {
        "promotion_key": "order-promotion-key",
        "promotion_id": "KM-0001",
        "discount_percentage": Decimal("10"),
    }
    now = datetime.now(UTC)
    voucher = {
        "promotion_key": "code-promotion-key",
        "promotion_id": "KM-0002",
        "code": "BOIBIEN",
        "promotion_status": "ENABLED",
        "promotion_start_date": now - timedelta(days=1),
        "promotion_end_date": now + timedelta(days=1),
        "promotion_used_amount": 0,
        "promotion_quantity": 10,
        "threshold_price": 0,
        "discount_percentage": Decimal("10"),
    }

    async def increment_used(_db, key):
        if key == voucher["promotion_key"]:
            voucher["promotion_used_amount"] += 1
        return True

    eligible_order_promotions = AsyncMock(return_value=[order_promotion])
    monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", eligible_order_promotions)
    monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", AsyncMock(return_value=voucher))
    monkeypatch.setattr(promotion_repository, "update_a_promotion_used_amount_increment", increment_used)
    consume = AsyncMock(wraps=promotion_service.consume_promotion)
    monkeypatch.setattr(promotion_service, "consume_promotion", consume)
    product_promotions = AsyncMock(return_value={})
    monkeypatch.setattr(promotion_service, "product_promotions_for_products", product_promotions)

    async def place(previous_quote, *, voucher_code=None):
        return await checkout_service.place_cod_order(
            session_factory,
            account_key=_ACCOUNT_KEY,
            shipping=_SHIPPING,
            voucher_code=voucher_code,
            previous_quote=previous_quote,
        )

    async def preview(*, voucher_code=None):
        return await checkout_service.build_checkout_quote(
            session_factory, _ACCOUNT_KEY, voucher_code=voucher_code,
        )

    return SimpleNamespace(
        db=db,
        session_factory=session_factory,
        variant=variant,
        place=place,
        preview=preview,
        order=order,
        order_promotion=order_promotion,
        voucher=voucher,
        transaction_outcomes=transaction_outcomes,
        eligible_order_promotions=eligible_order_promotions,
        product_promotions=product_promotions,
        deduct=deduct,
        consume=consume,
        create_order=create_order,
        add_detail=add_detail,
    )


def _previous_quote(checkout_quote):
    return {
        "subtotal": checkout_quote["subtotal"],
        "quote_token": checkout_quote["quote_token"],
        "selected_discount": checkout_quote["discount_amount"],
        "selected_source": checkout_quote["selected_source"],
    }


@pytest.mark.parametrize("previous_quote", [
    pytest.param({"subtotal": 500_000, "selected_discount": 45_000, "selected_source": "ORDER"}, id="discount"),
    pytest.param({"subtotal": 500_000, "selected_discount": 50_000, "selected_source": "CODE"}, id="source"),
    pytest.param({"subtotal": 510_000, "selected_discount": 50_000, "selected_source": "ORDER"}, id="subtotal"),
    pytest.param(None, id="missing"),
    pytest.param({"subtotal": "không hợp lệ", "selected_discount": 50_000, "selected_source": "ORDER"}, id="invalid"),
])
# UC-19 AC-9: Kiểm tra lại giá và khuyến mãi
def test_uc19_ac9_reconfirm_when_discount_changed(checkout, previous_quote):
    with pytest.raises(errors.DiscountChangedError):
        asyncio.run(checkout.place(previous_quote))

    checkout.deduct.assert_not_awaited()
    checkout.consume.assert_not_awaited()
    checkout.create_order.assert_not_awaited()
    assert checkout.transaction_outcomes == ["rollback"]


# UC-19 AC-9: Hai đơn giá thay đổi nhưng tạm tính giữ nguyên.
def test_uc19_ac9_reconfirm_when_item_prices_change_with_same_subtotal(
    checkout, checkout_browser, monkeypatch,
):
    second_variant = SimpleNamespace(**vars(checkout.variant))
    second_key = "second-variant"
    quantities = {_VARIANT_KEY: 1, second_key: 1}
    variants = {_VARIANT_KEY: checkout.variant, second_key: second_variant}
    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", AsyncMock(return_value=quantities))
    monkeypatch.setattr(checkout_service, "get_cart_variants", AsyncMock(return_value=variants))
    monkeypatch.setattr(shopping_service, "get_cart_variants", AsyncMock(return_value=variants))
    monkeypatch.setattr(shopping_service.catalog, "get_stock", AsyncMock(return_value=quantities))
    monkeypatch.setattr(
        checkout_service.catalog_facade, "lock_stock",
        AsyncMock(return_value={key: {"quantity": 1} for key in quantities}),
    )
    old_quote = asyncio.run(checkout.preview())
    checkout.variant.variant_sell_price -= 20_000
    second_variant.variant_sell_price += 20_000
    new_quote = asyncio.run(checkout.preview())
    assert old_quote["subtotal"] == new_quote["subtotal"] == 1_000_000
    assert old_quote["quote_token"] != new_quote["quote_token"]

    response = _checkout_form(checkout_browser, old_quote, "cod", _SHIPPING)

    assert response.status_code == 409
    assert f'name="quote_token" value="{new_quote["quote_token"]}"' in response.text
    assert _SHIPPING["name"] in response.text
    checkout.deduct.assert_not_awaited()
    checkout.consume.assert_not_awaited()
    checkout.create_order.assert_not_awaited()
    assert checkout.transaction_outcomes == ["rollback"]

    response = _checkout_form(checkout_browser, new_quote, "cod", _SHIPPING)

    assert response.status_code == 303
    assert checkout.transaction_outcomes == ["rollback", "commit"]
    assert {
        call.kwargs["variant_key"]: call.kwargs["unit_price"] for call in checkout.add_detail.await_args_list
    } == {_VARIANT_KEY: 480_000, second_key: 520_000}


# UC-19 AC-11: Lượt giảm nhưng khuyến mãi vẫn hợp lệ
def test_uc19_ac11_no_reconfirm_when_only_usage_drops(checkout):
    code = checkout.voucher["code"]
    displayed = asyncio.run(checkout.preview(voucher_code=code))
    assert checkout.voucher["promotion_used_amount"] == 0
    assert displayed["selected_source"] == "CODE"
    checkout.voucher["promotion_used_amount"] = 1

    assert asyncio.run(checkout.place(_previous_quote(displayed), voucher_code=code)) == checkout.order

    checkout.consume.assert_awaited_once_with(checkout.db, checkout.voucher["promotion_key"])
    assert checkout.voucher["promotion_used_amount"] == 2
    assert checkout.create_order.await_args.kwargs["discount_amount"] == displayed["discount_amount"]
    assert checkout.create_order.await_args.kwargs["total_price"] == displayed["total_price"]
    assert checkout.transaction_outcomes == ["commit"]


# UC-19 AC-4: Đơn chỉ gắn 1 khuyến mãi
def test_uc19_ac4_order_links_only_selected_promotion(checkout):
    checkout.order_promotion["discount_percentage"] = Decimal("5")
    code = checkout.voucher["code"]
    displayed = asyncio.run(checkout.preview(voucher_code=code))

    asyncio.run(checkout.place(_previous_quote(displayed), voucher_code=code))

    checkout.create_order.assert_awaited_once()
    order = checkout.create_order.await_args.kwargs
    assert order["code_promotion_key"] == checkout.voucher["promotion_key"]
    assert order["order_promotion_key"] is None
    checkout.consume.assert_awaited_once_with(checkout.db, checkout.voucher["promotion_key"])


# UC-19 AC-2: Tổng thanh toán đúng công thức
def test_uc19_ac2_total_uses_product_promotion_subtotal(checkout):
    checkout.variant.variant_sell_price = 625_000
    checkout.product_promotions.return_value = {
        _PRODUCT_KEY: {
            "promotion_key": "product-promotion-key",
            "promotion_id": "KM-0003",
            "discount_percentage": Decimal("20"),
        },
    }

    displayed = asyncio.run(checkout.preview())
    assert displayed["subtotal"] == 500_000
    assert displayed["discount_amount"] == 50_000
    assert displayed["total_price"] == 462_000

    asyncio.run(checkout.place(_previous_quote(displayed)))

    assert checkout.eligible_order_promotions.await_args.args[1] == 500_000
    checkout.create_order.assert_awaited_once()
    order = checkout.create_order.await_args.kwargs
    assert order["discount_amount"] == 50_000
    assert order["shipping_fee"] == 12_000
    assert order["total_price"] == 462_000
    checkout.add_detail.assert_awaited_once_with(
        checkout.db,
        order_key=checkout.order["order_key"],
        variant_key=_VARIANT_KEY,
        quantity=1,
        unit_price=625_000,
        cost_price=200_000,
        net_amount=450_000,
        product_promotion_key="product-promotion-key",
    )


@pytest.fixture
def checkout_browser(checkout, monkeypatch):
    from app.main import app
    from app.modules.identity.facade import Role
    from app.security import session

    actor = SimpleNamespace(account_key=_ACCOUNT_KEY, role=Role.CUSTOMER)
    monkeypatch.setattr(session, "authenticate_session", AsyncMock(return_value=actor))
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: checkout.session_factory)
    monkeypatch.setitem(
        app.state._state, "identity",
        SimpleNamespace(account=SimpleNamespace(get_account_details=AsyncMock(return_value=None))),
    )
    with TestClient(app, base_url="https://sobie.test", follow_redirects=False) as client:
        client.cookies.set("storefront_session", "customer-session")
        yield client


@pytest.fixture
def qr_enabled(monkeypatch):
    monkeypatch.setattr(Config, "QR_PAYMENT_ENABLED", True)


def _checkout_form(client, quote, method, recipient):
    return client.post(
        f"/checkout/{method}",
        headers={"Origin": "https://sobie.test"},
        data=recipient | {
            "voucher_code": quote["voucher_code"],
            "quoted_subtotal": quote["subtotal"],
            "quote_token": quote["quote_token"],
            "quoted_discount": quote["discount_amount"],
            "quoted_source": quote["selected_source"],
        },
    )


# UC-19 AC-1 / Main 7: Trang xác nhận sau khi đặt COD
def test_uc19_ac1_cod_redirects_to_order_placed(checkout_browser, monkeypatch):
    code = "8XYZ2345"
    placed = AsyncMock(return_value={"order_code": code})
    lookup = AsyncMock(return_value={
        "order_code": code,
        "order_status": "PENDING",
        "payment_label": "Thanh toán khi nhận hàng (COD)",
        "total_label": "512.000₫",
        "payment_name": "COD",
        "subtotal": 500_000,
        "shipping_fee": 12_000,
        "product_discount": 0,
        "discount_amount": 0,
    })
    monkeypatch.setattr(checkout_service, "place_cod_order", placed)
    monkeypatch.setattr(customer_orders, "get_customer_order", lookup)

    response = checkout_browser.post(
        "/checkout/cod",
        headers={"Origin": "https://sobie.test"},
        data=_SHIPPING,
    )

    detail_path = f"/account/orders/{code}"
    assert response.status_code == 303
    assert response.headers["location"] == f"{detail_path}/placed"
    assert response.headers["cache-control"] == "no-store"

    confirmation = checkout_browser.get(response.headers["location"])

    assert confirmation.status_code == 200
    assert confirmation.headers["cache-control"] == "no-store"
    assert "<h1>Đặt hàng thành công</h1>" in confirmation.text
    assert f"Mã đơn hàng: <strong>{code}</strong>" in confirmation.text
    assert "Thanh toán khi nhận hàng (COD)" in confirmation.text
    assert "512.000₫" in confirmation.text
    assert 'href="/">Tiếp tục mua sắm</a>' in confirmation.text
    assert f'href="{detail_path}">Chi tiết đơn hàng</a>' in confirmation.text
    placed.assert_awaited_once()
    lookup.assert_awaited_once_with(placed.await_args.args[0], _ACCOUNT_KEY, code)


# UC-20 AC-1 / Main 4: Mở chi tiết để khách xem VietQR
def test_uc20_ac1_qr_redirects_to_order_detail(checkout_browser, monkeypatch, qr_enabled):
    code = "8XYZ2345"
    placed = AsyncMock(return_value={"order_code": code})
    monkeypatch.setattr(checkout_service, "place_qr_order", placed)

    response = checkout_browser.post(
        "/checkout/qr",
        headers={"Origin": "https://sobie.test"},
        data=_SHIPPING,
    )

    assert response.status_code == 303
    assert response.headers["location"] == f"/account/orders/{code}"
    placed.assert_awaited_once()


@pytest.mark.parametrize("method", ["cod", "qr"])
@pytest.mark.parametrize("profile_complete", [True, False], ids=["saved-profile", "incomplete-profile"])
def test_uc19_ac16_ac17_order_uses_final_recipient_fields(
    checkout, checkout_browser, method, profile_complete, monkeypatch,
):
    monkeypatch.setattr(Config, "QR_PAYMENT_ENABLED", method == "qr")
    saved = _SHIPPING | {"complete": profile_complete}
    checkout_service.identity_service.account_checkout_profile.return_value = saved
    quote = asyncio.run(checkout.preview())
    recipient = _SHIPPING | {"name": "Người nhận đơn", "phone": "0901234567", "ward": "Phường khác"}

    response = _checkout_form(checkout_browser, quote, method, recipient)

    assert response.status_code == 303
    expected_location = "/account/orders/8XYZ2345"
    if method == "cod":
        expected_location += "/placed"
    assert response.headers["location"] == expected_location
    assert checkout.create_order.await_args.kwargs["shipping"] == recipient
    assert checkout_service.order_repository.read_a_payment_key_by_name.await_args.args[-1] == method.upper()
    assert saved["name"] == _SHIPPING["name"]
    assert saved["phone"] == _SHIPPING["phone"]
    assert saved["ward"] == _SHIPPING["ward"]


def test_uc19_ac15_checkout_waits_for_customer_to_copy_profile(checkout_browser):
    saved = _SHIPPING | {"complete": True}
    checkout_service.identity_service.account_checkout_profile.return_value = saved

    response = checkout_browser.get("/checkout")

    assert response.status_code == 200
    assert "Sử dụng thông tin hồ sơ" in response.text
    assert re.search(r'name="name"[^>]*form="place-form" value=""', response.text)


def test_uc19_ac9_checkout_retains_recipient_and_payment_after_new_quote(checkout, checkout_browser, qr_enabled):
    quote = asyncio.run(checkout.preview(voucher_code=checkout.voucher["code"]))
    quote["subtotal"] += 50_000
    recipient = _SHIPPING | {"name": "Người nhận khác"}

    response = _checkout_form(checkout_browser, quote, "qr", recipient)

    assert response.status_code == 409
    assert "Người nhận khác" in response.text
    assert 'name="pay_method" value="qr" checked' in response.text
    assert f'name="voucher_code" id="place-voucher" value="{checkout.voucher["code"]}"' in response.text
    checkout.create_order.assert_not_awaited()


@pytest.mark.parametrize("method", ["cod", "qr"])
def test_uc19_ac7_checkout_requires_complete_recipient(checkout, checkout_browser, method, monkeypatch):
    monkeypatch.setattr(Config, "QR_PAYMENT_ENABLED", method == "qr")
    quote = asyncio.run(checkout.preview())
    recipient = _SHIPPING | {"name": "Địa chỉ đang nhập", "ward": ""}

    response = _checkout_form(checkout_browser, quote, method, recipient)

    assert response.status_code == 400
    assert "Địa chỉ đang nhập" in response.text
    checkout.create_order.assert_not_awaited()
    checkout.deduct.assert_not_awaited()


@pytest.mark.parametrize(("quantity", "stock", "reason"), [(1, 0, "Hết hàng"), (2, 1, "Chỉ còn 1")])
# UC-19 AC-5: Hết hàng lúc xác nhận
def test_uc19_ac5_blocks_checkout_with_insufficient_stock(
    checkout, checkout_browser, monkeypatch, quantity, stock, reason,
):
    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", AsyncMock(return_value={_VARIANT_KEY: quantity}))
    monkeypatch.setattr(shopping_service.catalog, "get_stock", AsyncMock(return_value={_VARIANT_KEY: stock}))
    monkeypatch.setattr(checkout_service.catalog_facade, "lock_stock", AsyncMock(return_value={_VARIANT_KEY: {"quantity": stock}}))

    response = checkout_browser.get("/checkout")
    assert response.status_code == 200
    assert reason in response.text
    assert 'form="place-form" class="co-btn co-btn--primary co-place" disabled' in response.text
    assert "Quay lại giỏ hàng để sửa" in response.text

    rejected = checkout_browser.post(
        "/checkout/cod", headers={"Origin": "https://sobie.test"}, data=_SHIPPING,
    )
    assert rejected.status_code == 409
    assert "Đồ bơi (size M)" in rejected.text
    checkout.create_order.assert_not_awaited()
    checkout.deduct.assert_not_awaited()
    assert checkout.transaction_outcomes == ["rollback"]


# UC-20 AC-6: Hết hàng lúc xác nhận
def test_uc20_ac6_blocks_qr_order_when_stock_runs_out(checkout, checkout_browser, monkeypatch, qr_enabled):
    monkeypatch.setattr(shopping_service.catalog, "get_stock", AsyncMock(return_value={_VARIANT_KEY: 0}))
    monkeypatch.setattr(checkout_service.catalog_facade, "lock_stock", AsyncMock(return_value={_VARIANT_KEY: {"quantity": 0}}))
    response = checkout_browser.post(
        "/checkout/qr", headers={"Origin": "https://sobie.test"}, data=_SHIPPING,
    )
    assert response.status_code == 409
    assert "Hết hàng" in response.text
    assert 'form="place-form" class="co-btn co-btn--primary co-place" disabled' in response.text
    checkout.create_order.assert_not_awaited()
    checkout.deduct.assert_not_awaited()
    assert checkout.transaction_outcomes == ["rollback"]


@pytest.mark.parametrize("expired", [False, True])
# UC-20 AC-4: Xem lại mã QR
def test_uc20_ac4_placed_page_displays_pending_qr(checkout_browser, monkeypatch, expired, qr_enabled):
    code = "8XYZ2345"
    monkeypatch.setattr(customer_orders, "get_customer_order", AsyncMock(return_value={
        "order_code": code, "order_status": "PENDING", "payment_name": "QR", "payment_label": "Chuyển khoản QR",
        "subtotal": 500_000, "product_discount": 100_000, "shipping_fee": 12_000, "discount_amount": 0,
        "total_label": "412.000₫", "show_qr": not expired, "payment_deadline": "05/12/2026 10:00",
        "payment_note": "Đơn hàng đã hết hạn thanh toán." if expired else "",
        "transfer_content": f"SOBIE{code}", "vietqr_image_url": "/static/example.png",
    }))
    response = checkout_browser.get(f"/account/orders/{code}/placed")
    assert response.status_code == 200
    assert ("Hạn thanh toán: 05/12/2026 10:00" in response.text) is not expired
    assert (f"Mã VietQR thanh toán đơn {code}" in response.text) is not expired
    assert ("Đơn hàng đã hết hạn thanh toán." in response.text) is expired
    assert "Giảm theo sản phẩm" in response.text


# UC-19 AC-14: Báo giá cũ không cho đặt bất kỳ size nào sau khi sản phẩm cha ngừng bán.
def test_uc19_ac14_rejects_stale_checkout_after_product_stops_selling(pr25):
    product = pr25.product(variants=(("M", 300_000, 5), ("L", 320_000, 3)))
    account = pr25.customer()
    shopper = pr25.client(account)
    staff = pr25.staff_client()
    for variant_key in product.sizes.values():
        pr25.sql("""
            INSERT INTO shopping.cart_item (cart_item_cart_key, cart_item_variant_key, cart_item_quantity)
            SELECT cart_key, $2, 1 FROM shopping.cart WHERE cart_account_key = $1
        """, account.key, variant_key)

    checkout_path = "/checkout"
    before = shopper.get(checkout_path)
    assert before.status_code == 200
    fields = dict(re.findall(r'name="(quote_token|quoted_subtotal|quoted_discount|quoted_source)" value="([^"]*)"', before.text))
    assert len(fields) == 4 and fields["quote_token"]
    status = staff.post(
        f"/portal/catalog/products/{product.key}/status",
        headers=pr25.origin, data={"status": "INACTIVE"},
    )
    assert status.status_code == 303
    rejected = shopper.post(checkout_path + "/cod", headers=pr25.origin, data=_SHIPPING | fields)
    assert rejected.status_code == 409, rejected.text
    assert not pr25.sql('SELECT 1 FROM ordering."order" WHERE order_account_key = $1', account.key)
    assert sorted(row[0] for row in pr25.sql(
        "SELECT variant_quantity FROM catalog.variant WHERE variant_product_key = $1", product.key,
    )) == [3, 5]
    assert len(pr25.sql("""
        SELECT 1 FROM shopping.cart_item JOIN shopping.cart ON cart_key = cart_item_cart_key
        WHERE cart_account_key = $1
    """, account.key)) == 2


# UC-16 AC-7/8: Đơn đã đặt giữ đơn giá, giỏ và checkout dùng giá bán mới.
def test_uc16_ac7_ac8_checkout_reconfirms_current_price_and_keeps_order_snapshot(pr25):
    product = pr25.product(variants=(("M", 300_000, 5),))
    variant_key = product.sizes["M"]
    size_key = pr25.sql("SELECT variant_size_key FROM catalog.variant WHERE variant_key = $1", variant_key)[0][0]
    account = pr25.customer()
    shopper, staff = pr25.client(account), pr25.staff_client()
    checkout_path = "/checkout"

    def add():
        added = shopper.post("/api/v1/storefront/shopping/cart/items", headers=pr25.origin, json={
            "variant_key": str(variant_key), "quantity": 1,
        })
        assert added.status_code == 200, added.text

    def quote(page):
        fields = dict(re.findall(r'name="(quote_token|quoted_subtotal|quoted_discount|quoted_source)" value="([^"]*)"', page.text))
        assert len(fields) == 4 and fields["quote_token"]
        return fields

    def order_prices():
        return [row[0] for row in pr25.sql("""
            SELECT order_detail_unit_price
            FROM ordering.order_detail JOIN ordering."order" ON order_detail_order_key = order_key
            WHERE order_account_key = $1 ORDER BY order_created_date
        """, account.key)]

    try:
        add()
        created = shopper.post(checkout_path + "/cod", headers=pr25.origin, data=_SHIPPING | quote(shopper.get(checkout_path)))
        assert created.status_code == 303, created.text
        assert order_prices() == [300_000]
        add()
        old_quote = quote(shopper.get(checkout_path))

        saved = staff.post(f"/portal/catalog/products/{product.key}/variants", headers=pr25.origin, data={
            f"sell_price_{size_key}": "350000",
        })
        assert saved.status_code == 303, saved.text
        assert shopper.get("/api/v1/storefront/shopping/cart").json()["items"][0]["original_unit_price"] == 350_000

        stale = shopper.post(checkout_path + "/cod", headers=pr25.origin, data=_SHIPPING | old_quote)
        assert stale.status_code == 409, stale.text
        assert order_prices() == [300_000]
        new_quote = quote(stale)
        assert new_quote["quote_token"] != old_quote["quote_token"]
        accepted = shopper.post(checkout_path + "/cod", headers=pr25.origin, data=_SHIPPING | new_quote)
        assert accepted.status_code == 303, accepted.text
        assert order_prices() == [300_000, 350_000]
    finally:
        pr25.sql('DELETE FROM ordering."order" WHERE order_account_key = $1', account.key)
