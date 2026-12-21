import asyncio
import re
from contextlib import asynccontextmanager
from threading import Thread
from time import monotonic, sleep
from urllib.parse import urlencode
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
import uvicorn
from fastapi.testclient import TestClient
from playwright.sync_api import Error, expect, sync_playwright

from app.modules.identity.services import accounts as identity_accounts
from app.modules.identity.services import sessions as identity_sessions
from app.main import app
from app.modules.catalog.schemas import HomePage, ProductDetail
from app.modules.catalog.services import home, product_detail
from app.modules.catalog.repository import taxonomy, storefront
from app.modules.identity.facade import AccountFormError, AuthenticatedSession, Role
from app.modules.ordering.services import checkout, customer_orders
from app.modules.shopping.repository import carts as cart_repository
from app.modules.shopping.repository import wishlists as wishlist_repository
from app.modules.shopping.services import carts as cart_service
from app.modules.shopping.services import header_counts as shopping_service
from app.modules.shopping.services import wishlists as wishlist_service


CATALOG_KEY = UUID("00000000-0000-0000-0000-000000000001")
SEARCH = "/products"
CATEGORY = f"{SEARCH}?{urlencode({'category': 'Kính bơi'})}"
COLLECTION = f"{SEARCH}?{urlencode({'collection': 'Mùa hè'})}"
FINS = f"{SEARCH}?{urlencode({'category': 'Chân vịt'})}"
PRODUCT = "/products/SP-0001"
ABOUT = "/pages/about"
PROFILE = "/account/profile"
ORDERS = "/account/orders"


@pytest.fixture
def storefront_app(monkeypatch):
    repo = SimpleNamespace(
        read_taxonomies=AsyncMock(return_value=[{"key": CATALOG_KEY, "name": "Kính bơi"}]),
        read_collections_for_staff=AsyncMock(return_value=[
            {
                "key": CATALOG_KEY, "name": "Mùa hè",
                "banner_image": "/static/images/collections/he-2026.jpg",
                "banner_description": None, "home_order_no": None,
            },
        ]),
        read_products_for_storefront=AsyncMock(return_value=[]),
        read_taxonomies_for_navigation=AsyncMock(return_value=()),
    )
    monkeypatch.setattr(taxonomy, "read_taxonomies", repo.read_taxonomies)
    monkeypatch.setattr(taxonomy, "read_collections_for_staff", repo.read_collections_for_staff)
    monkeypatch.setattr(storefront, "read_products_for_storefront", repo.read_products_for_storefront)
    monkeypatch.setattr(storefront, "read_taxonomies_for_navigation", repo.read_taxonomies_for_navigation)
    product = ProductDetail(
        key=uuid4(), product_id="SP-0001", name="Sản phẩm kiểm thử", description=None,
        category_key=CATALOG_KEY, category="Kính bơi", gender="Nữ", traits=(), images=(),
        variants=(), minimum_price=None, maximum_price=None, related=(),
        size_guide=None, accessory_editorial=None,
    )
    monkeypatch.setattr(home, "get_home_page", AsyncMock(return_value=HomePage()))
    monkeypatch.setattr(product_detail, "get_product_detail", AsyncMock(return_value=product))
    return app


# UC-18 AC-15: Số trên biểu tượng giỏ hàng đúng ở mọi trang
def test_uc18_ac15_customer_cart_badge_on_storefront_pages(storefront_app, monkeypatch):
    customer = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    employee = AuthenticatedSession(uuid4(), uuid4(), Role.EMPLOYEE)
    auth = AsyncMock(side_effect=lambda session_factory, token, portal: {"customer": customer, "employee": employee}[token])
    counts = AsyncMock(return_value={"cart_count": 3, "wishlist_count": 0})
    monkeypatch.setattr(identity_sessions, "authenticate_session", auth)
    monkeypatch.setattr(shopping_service, "get_header_counts", counts)
    monkeypatch.setattr(wishlist_service, "is_product_liked", AsyncMock(return_value=False))
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value={
        "name": "Khách kiểm thử", "email": "customer@example.com",
    }))
    monkeypatch.setattr(identity_accounts, "update_profile", AsyncMock(
        side_effect=AccountFormError("name", "Tên không hợp lệ"),
    ))
    monkeypatch.setattr(checkout, "build_checkout_quote", AsyncMock(return_value={"cart_empty": True, "lines": [], "has_blocked_lines": False}))
    monkeypatch.setattr(customer_orders, "list_customer_orders", AsyncMock(return_value={
        "orders": [], "counts": {}, "total_count": 0, "page": 1, "pages": 1,
    }))
    monkeypatch.setattr(customer_orders, "get_customer_order", AsyncMock(return_value=None))

    with TestClient(storefront_app, base_url="https://testserver", follow_redirects=False) as client:
        html = {"Accept": "text/html"}
        client.cookies.set("storefront_session", "customer")
        paths = {
            "/": 200, CATEGORY: 200, COLLECTION: 200, FINS: 200, SEARCH: 200, PRODUCT: 200,
            ABOUT: 200, "/pages/policy": 200, "/pages/faq": 200, PROFILE: 200,
            "/checkout": 200, ORDERS: 200, ORDERS + "/UNKNOWN": 404,
            "/khong-ton-tai": 404,
        }
        for path, status in paths.items():
            counts.reset_mock()
            response = client.get(path, headers=html)
            assert response.status_code == status, path
            assert re.search(r'<output\b[^>]*id="cart-count"(?![^>]*\bhidden\b)[^>]*>3</output>', response.text), path
            counts.assert_awaited_once_with(app.state.session_factory, customer.account_key)

        counts.reset_mock()
        response = client.post(PROFILE, data={"name": ""}, headers=html | {"Origin": "https://testserver"})
        assert response.status_code == 400
        assert re.search(r'<output\b[^>]*id="cart-count"(?![^>]*\bhidden\b)[^>]*>3</output>', response.text)
        counts.assert_awaited_once_with(app.state.session_factory, customer.account_key)

        counts.reset_mock()
        assert client.get(ABOUT, headers=html | {"HX-Request": "true"}).status_code == 200
        assert client.get("/api/v1/storefront/catalog/navigation", headers=html).status_code == 200
        assert client.get("/").status_code == 200
        client.cookies.set("storefront_session", "employee")
        assert client.get(ABOUT, headers=html).status_code == 200
        counts.assert_not_awaited()


@pytest.fixture
def storefront_origin(storefront_app):
    config = uvicorn.Config(storefront_app, host="127.0.0.1", port=0, lifespan="off", log_level="warning")
    server = uvicorn.Server(config)
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = monotonic() + 10
        while not server.started and thread.is_alive() and monotonic() < deadline:
            sleep(0.01)
        assert server.started, "Uvicorn did not start the Playwright test server."
        port = server.servers[0].sockets[0].getsockname()[1]
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        assert not thread.is_alive(), "Uvicorn did not stop the Playwright test server."


# UC-18 AC-15: Số trên biểu tượng giỏ hàng đúng ở mọi trang
def test_uc18_ac15_cart_badge_excludes_sold_out_and_discontinued_lines(monkeypatch):
    @asynccontextmanager
    async def session_factory():
        yield object()

    medium, large, sold_out, discontinued = (uuid4() for _ in range(4))
    quantities = {medium: 2, large: 1, sold_out: 4, discontinued: 5}
    variants = {
        key: SimpleNamespace(sellable=key != discontinued)
        for key in quantities
    }
    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", AsyncMock(return_value=quantities))
    monkeypatch.setattr(cart_service, "get_cart_variants", AsyncMock(return_value=variants))
    monkeypatch.setattr(cart_service.catalog, "get_stock", AsyncMock(return_value={
        medium: 2, large: 1, sold_out: 0, discontinued: 10,
    }))
    monkeypatch.setattr(wishlist_repository, "read_a_wishlist_item_count", AsyncMock(return_value=0))

    assert asyncio.run(shopping_service.get_header_counts(session_factory, uuid4()))["cart_count"] == 3


@pytest.fixture
def storefront_page(browser_type_launch_args):
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(**(browser_type_launch_args | {
                "channel": "msedge", "ignore_default_args": ["--disable-back-forward-cache"],
            }))
        except Error as exc:
            pytest.skip(f"Không khởi động được trình duyệt Edge: {exc.message.splitlines()[0]}")
        try:
            yield browser.new_page()
        finally:
            browser.close()


def _set_guest_quantity(page, quantity):
    page.evaluate("""quantity => localStorage.setItem('sobie.guest-cart', JSON.stringify({
        items: [{variant_key: '00000000-0000-0000-0000-000000000001', quantity}],
    }))""", quantity)


# UC-18 AC-16: Khách vãng lai chuyển trang
def test_uc18_ac16_guest_cart_badge_after_navigation(storefront_origin, storefront_page):
    page = storefront_page
    assert page.goto(storefront_origin + ABOUT, wait_until="domcontentloaded").status == 200
    _set_guest_quantity(page, 2)
    assert page.goto(storefront_origin + CATEGORY, wait_until="domcontentloaded").status == 200
    expect(page.locator("#cart-count")).to_have_text("2")
    expect(page.locator("#cart-count")).to_be_visible()


# UC-18 AC-17: Quay lại trang trước bằng nút Back
def test_uc18_ac17_guest_cart_badge_after_back(storefront_origin, storefront_page):
    page = storefront_page
    assert page.goto(storefront_origin + ABOUT, wait_until="domcontentloaded").status == 200
    _set_guest_quantity(page, 1)
    assert page.goto(storefront_origin + CATEGORY, wait_until="domcontentloaded").status == 200
    expect(page.locator("#cart-count")).to_have_text("1")
    assert page.goto(storefront_origin + PRODUCT, wait_until="domcontentloaded").status == 200
    _set_guest_quantity(page, 2)
    page.go_back(wait_until="commit")
    expect(page).to_have_url(storefront_origin + CATEGORY)
    expect(page.locator("#cart-count")).to_have_text("2")
    expect(page.locator("#cart-count")).to_be_visible()

    # Exercise the restore handler even when the browser reloads this page on Back.
    _set_guest_quantity(page, 3)
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
    expect(page.locator("#cart-count")).to_have_text("3")


# UC-18 AC-6: Gộp giỏ khi đăng nhập
def test_uc18_ac6_guest_cart_merges_on_storefront_landing(storefront_origin, storefront_page, monkeypatch):
    actor = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=actor))
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value=None))
    monkeypatch.setattr(shopping_service, "get_header_counts", AsyncMock(return_value={
        "cart_count": 0, "wishlist_count": 0,
    }))
    page = storefront_page
    page.goto(storefront_origin + ABOUT)
    _set_guest_quantity(page, 2)
    page.context.add_cookies([{"name": "storefront_session", "value": "customer", "url": storefront_origin}])
    requests = []

    def merge(route):
        requests.append(route.request.post_data)
        route.fulfill(json={"items": [{"status": "limited", "quantity": 1}]})

    page.route("**/api/v1/storefront/shopping/cart/merge", merge)
    page.route("**/api/v1/storefront/shopping/cart", lambda route: route.fulfill(json={"cart_count": 1, "items": []}))
    page.goto(storefront_origin + CATEGORY)
    expect(page.locator("#cart-merge-status")).to_have_text("Một số sản phẩm đã được điều chỉnh theo tồn kho.")
    expect(page.locator("#cart-count")).to_have_text("1")
    assert page.evaluate("localStorage.getItem('sobie.guest-cart')") is None
    assert len(requests) == 1
    assert "merge_key=" in requests[0] and "quantity=2" in requests[0]
    page.goto(storefront_origin + ABOUT)
    assert len(requests) == 1
