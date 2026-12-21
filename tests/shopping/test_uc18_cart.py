import pytest


CART_URL = "/api/v1/storefront/shopping/cart/items"


def cart_rows(pr25, account):
    return [tuple(row) for row in pr25.sql("""
        SELECT cart_item_variant_key, cart_item_quantity
        FROM shopping.cart_item JOIN shopping.cart ON cart_key = cart_item_cart_key
        WHERE cart_account_key = $1
    """, account.key)]


def add_to_cart(pr25, browser, variant, quantity, *, guest_quantity=0):
    return browser.post(CART_URL, headers=pr25.origin, json={
        "variant_key": str(variant), "quantity": quantity, "guest_quantity": guest_quantity,
    })


# UC-18 AC-1: Thêm biến thể còn hàng vào giỏ
def test_uc18_ac1_add_new_cart_line(pr25):
    account = pr25.customer()
    variant = pr25.product(variants=(("M", 300_000, 5),)).sizes["M"]
    response = add_to_cart(pr25, pr25.client(account), variant, 2)
    assert response.status_code == 200
    assert response.json() == {"quantity": 2, "cart_count": 2}
    assert cart_rows(pr25, account) == [(variant, 2)]


# UC-18 AC-2: Thêm biến thể đã có trong giỏ
def test_uc18_ac2_accumulate_quantity_on_same_line(pr25):
    account = pr25.customer()
    variant = pr25.product(variants=(("M", 300_000, 5),)).sizes["M"]
    browser = pr25.client(account)
    assert add_to_cart(pr25, browser, variant, 2).status_code == 200
    response = add_to_cart(pr25, browser, variant, 1)
    assert response.status_code == 200
    assert response.json() == {"quantity": 3, "cart_count": 3}
    assert cart_rows(pr25, account) == [(variant, 3)]


@pytest.mark.parametrize(("customer", "stock", "requested"), [
    pytest.param(True, 3, 2, id="customer"),
    pytest.param(True, 2, 1, id="customer-cart-already-at-stock-limit"),
    pytest.param(False, 3, 2, id="guest"),
])
# UC-18 AC-3: Vượt tồn kho
def test_uc18_ac3_overstock_returns_current_cart_quantity(pr25, customer, stock, requested):
    variant = pr25.product(variants=(("M", 300_000, stock),)).sizes["M"]
    account = pr25.customer()
    if customer:
        browser = pr25.client(account)
        assert add_to_cart(pr25, browser, variant, 2).status_code == 200
        guest_quantity = 0
    else:
        browser = pr25.client()
        guest_quantity = 2

    response = add_to_cart(pr25, browser, variant, requested, guest_quantity=guest_quantity)
    assert response.status_code == 409
    assert response.json() == {"message": f"Chỉ còn {stock} sản phẩm", "available": stock, "in_cart": 2}
    assert cart_rows(pr25, account) == ([(variant, 2)] if customer else [])


# UC-18 AC-12: Chặn thêm mọi size khi sản phẩm đã ngừng bán từ giao diện cũ
def test_uc18_ac12_reject_all_sizes_after_product_stops_selling(pr25):
    product = pr25.product(variants=(("S", 280_000, 5), ("M", 300_000, 5)))
    account = pr25.customer()
    browser = pr25.client(account)
    assert add_to_cart(pr25, browser, product.sizes["S"], 2).status_code == 200
    pr25.sql("UPDATE catalog.product SET product_status = 'INACTIVE' WHERE product_key = $1", product.key)
    for variant_key in product.sizes.values():
        response = add_to_cart(pr25, browser, variant_key, 1)
        assert response.status_code == 409
        assert response.json()["message"] == "Biến thể này không còn được bán."
    assert cart_rows(pr25, account) == [(product.sizes["S"], 2)]
