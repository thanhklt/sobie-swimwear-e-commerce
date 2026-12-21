import re
from unittest.mock import AsyncMock
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import accounts as identity_accounts
from app.modules.identity.services import sessions as identity_sessions


def login_from_detail(pr25, browser, account, product):
    login_url = pr25.page_data(browser.get(product.url))["loginUrl"]
    login_page = browser.get(login_url)
    assert login_page.status_code == 200
    assert f'action="/login?{urlencode({"return_url": product.url})}"' in login_page.text
    response = browser.post(
        login_url, headers=pr25.origin,
        data={"identifier": account.email, "password": account.password},
    )
    assert response.status_code == 303
    assert response.headers["location"] == product.url
    return pr25.page_data(browser.get(response.headers["location"]))


# UC-38 AC-1: Thả tim sản phẩm
def test_uc38_ac1_like_product(pr25):
    account = pr25.customer()
    product = pr25.product()
    browser = pr25.client(account)
    response = browser.put(product.wishlist_url, headers=pr25.origin)
    assert response.status_code == 200
    assert response.json() == {"liked": True, "wishlist_count": 1}
    assert len(pr25.wishlist(account, product)) == 1
    assert pr25.page_data(browser.get(product.url))["liked"] is True


@pytest.mark.parametrize("inactive", [True, False], ids=["inactive", "missing"])
# UC-38 AC-1: Thả tim sản phẩm
def test_uc38_ac1_reject_unavailable_product(pr25, inactive):
    account = pr25.customer()
    product_id = pr25.product(status="INACTIVE").id if inactive else pr25.next_product_id()
    url = f"/api/v1/storefront/shopping/wishlist/items/{product_id}"
    response = pr25.client(account).put(url, headers=pr25.origin)
    assert response.status_code == 404
    assert response.json() == {"message": "Không tìm thấy sản phẩm"}
    assert not pr25.sql("""
        SELECT 1 FROM shopping.wishlist_item
        JOIN shopping.wishlist ON wishlist_key = wishlist_item_wishlist_key
        WHERE wishlist_account_key = $1
    """, account.key)


# UC-38 AC-2: Bỏ tim sản phẩm
def test_uc38_ac2_unlike_product_is_idempotent(pr25):
    account = pr25.customer()
    product = pr25.product()
    pr25.seed_like(account, product)
    browser = pr25.client(account)
    for _ in range(2):
        response = browser.delete(product.wishlist_url, headers=pr25.origin)
        assert response.status_code == 200
        assert response.json() == {"liked": False, "wishlist_count": 0}
        assert not pr25.wishlist(account, product)
    assert pr25.page_data(browser.get(product.url))["liked"] is False
    missing_url = f"/api/v1/storefront/shopping/wishlist/items/{pr25.next_product_id()}"
    response = browser.delete(missing_url, headers=pr25.origin)
    assert response.status_code == 200
    assert response.json() == {"liked": False, "wishlist_count": 0}


# UC-38 AC-4: Không trùng sản phẩm
def test_uc38_ac4_repeat_like_keeps_single_record(pr25):
    account = pr25.customer()
    product = pr25.product()
    browser = pr25.client(account)
    response = browser.put(product.wishlist_url, headers=pr25.origin)
    assert response.status_code == 200 and response.json() == {"liked": True, "wishlist_count": 1}
    saved = pr25.wishlist(account, product)
    assert len(saved) == 1
    repeated = browser.put(product.wishlist_url, headers=pr25.origin)
    assert repeated.status_code == 200 and repeated.json() == {"liked": True, "wishlist_count": 1}
    assert pr25.wishlist(account, product) == saved


# UC-38 AC-5: Khách vãng lai bấm tim
def test_uc38_ac5_guest_cannot_like_or_unlike(pr25):
    account = pr25.customer()
    product = pr25.product()
    browser = pr25.client()
    assert browser.put(product.wishlist_url, headers=pr25.origin).status_code == 401
    assert not pr25.wishlist(account, product)
    pr25.seed_like(account, product)
    saved = pr25.wishlist(account, product)
    assert browser.delete(product.wishlist_url, headers=pr25.origin).status_code == 401
    assert pr25.wishlist(account, product) == saved


# UC-38 AC-5: Khách vãng lai bấm tim
def test_uc38_ac5_password_login_does_not_like_product(pr25):
    account = pr25.customer()
    product = pr25.product()
    browser = pr25.client()
    assert login_from_detail(pr25, browser, account, product)["liked"] is False
    assert not pr25.wishlist(account, product)
    response = browser.put(product.wishlist_url, headers=pr25.origin)
    assert response.status_code == 200 and response.json() == {"liked": True, "wishlist_count": 1}
    assert len(pr25.wishlist(account, product)) == 1


@pytest.mark.parametrize(("status", "price"), [("INACTIVE", 350_000), ("ACTIVE", None)], ids=["inactive-product", "no-priced-variant"])
# UC-38 AC-7: Sản phẩm ngừng bán trong danh sách
def test_uc38_ac7_discontinued_product_stays_listed_and_can_be_unliked(pr25, status, price):
    account = pr25.customer()
    product = pr25.product(status=status, variants=(("M", price, 5),))
    pr25.seed_like(account, product)
    browser = pr25.client(account)
    wishlist = browser.get("/api/v1/storefront/shopping/wishlist")
    assert wishlist.status_code == 200
    assert wishlist.json()["wishlist_count"] == 1
    item, = wishlist.json()["items"]
    assert item["product_id"] == product.id
    assert item["availability"] == "DISCONTINUED"
    assert item["detail_url"] is None

    response = browser.delete(product.wishlist_url, headers=pr25.origin)
    assert response.status_code == 200
    assert response.json() == {"liked": False, "wishlist_count": 0}
    assert not pr25.wishlist(account, product)


# UC-38 AC-8: Danh sách riêng theo tài khoản
def test_uc38_ac8_wishlist_is_scoped_to_each_account(pr25):
    first, second = pr25.customer(), pr25.customer()
    product = pr25.product()
    pr25.seed_like(first, product)
    browser = pr25.client(second)
    assert pr25.page_data(browser.get(product.url))["liked"] is False
    response = browser.delete(product.wishlist_url, headers=pr25.origin)
    assert response.status_code == 200 and response.json() == {"liked": False, "wishlist_count": 0}
    assert not pr25.wishlist(second, product)
    assert len(pr25.wishlist(first, product)) == 1
    assert pr25.page_data(pr25.client(first).get(product.url))["liked"] is True


# UC-38 AC-9: Bảo toàn sản phẩm đã thích trước khi đăng nhập trở lại
def test_uc38_ac9_password_login_preserves_existing_like(pr25):
    account = pr25.customer()
    product = pr25.product()
    pr25.seed_like(account, product)
    saved = pr25.wishlist(account, product)
    browser = pr25.client()
    assert login_from_detail(pr25, browser, account, product)["liked"] is True
    assert pr25.wishlist(account, product) == saved


# UC-38 AC-10: Số trên biểu tượng yêu thích đúng ở mọi trang
def test_uc38_ac10_wishlist_badge_includes_unavailable_products(monkeypatch):
    from app.main import app
    from app.modules.identity.facade import AuthenticatedSession, Role
    from app.modules.shopping.services import header_counts as shopping_service

    actor = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=actor))
    counts = AsyncMock(return_value={"cart_count": 0, "wishlist_count": 3})
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value=None))
    monkeypatch.setattr(shopping_service, "get_header_counts", counts)

    with TestClient(app) as client:
        client.cookies.set("storefront_session", "customer")
        for path, status in (("/pages/about", 200), ("/admin/khong-ton-tai", 404)):
            response = client.get(path, headers={"Accept": "text/html"})
            assert response.status_code == status
            assert re.search(
                r'<output\b[^>]*id="wishlist-count"(?![^>]*\bhidden\b)[^>]*>3</output>', response.text,
            )
    assert counts.await_count == 2


# UC-38 AC-11: Sản phẩm hết hàng trong danh sách
def test_uc38_ac11_out_of_stock_product_can_be_opened_and_unliked(pr25):
    account = pr25.customer()
    sold_out = pr25.product(variants=(("M", 350_000, 0), ("L", None, 5)))
    available = pr25.product(variants=(("M", 350_000, 2),))
    pr25.seed_like(account, sold_out)
    pr25.seed_like(account, available)
    browser = pr25.client(account)

    response = browser.get("/api/v1/storefront/shopping/wishlist")
    assert response.status_code == 200
    view = response.json()
    assert view["wishlist_count"] == 2
    items = {item["product_id"]: item for item in view["items"]}
    assert items[sold_out.id]["availability"] == "OUT_OF_STOCK"
    assert items[available.id]["availability"] == "AVAILABLE"
    assert items[sold_out.id]["detail_url"] == sold_out.url
    assert browser.get(items[sold_out.id]["detail_url"], headers={"Accept": "text/html"}).status_code == 200
    removed = browser.delete(sold_out.wishlist_url, headers=pr25.origin)
    assert removed.status_code == 200
    assert removed.json() == {"liked": False, "wishlist_count": 1}
    assert not pr25.wishlist(account, sold_out)
