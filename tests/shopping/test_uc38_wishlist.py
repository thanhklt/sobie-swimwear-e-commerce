from urllib.parse import urlencode

import pytest


def login_from_detail(pr25, browser, account, product):
    login_url = pr25.page_data(browser.get(product.url))["loginUrl"]
    login_page = browser.get(login_url)
    assert login_page.status_code == 200
    assert f'action="/api/v1/identity/login?{urlencode({"return_url": product.url})}"' in login_page.text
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
    url = f"/api/v1/shopping/wishlist/items/{product_id}"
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
    missing_url = f"/api/v1/shopping/wishlist/items/{pr25.next_product_id()}"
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


# UC-38 AC-7: Sản phẩm ngừng bán trong danh sách
def test_uc38_ac7_unlike_inactive_product(pr25):
    account = pr25.customer()
    product = pr25.product(status="INACTIVE")
    pr25.seed_like(account, product)
    response = pr25.client(account).delete(product.wishlist_url, headers=pr25.origin)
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
