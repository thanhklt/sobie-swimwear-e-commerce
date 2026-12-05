_PAGE = "/account/wishlist"
_HTML = {"Accept": "text/html"}


# UC-38 AC-3: Xem danh sách yêu thích
def test_uc38_ac3_wishlist_page_lists_newest_first(pr25):
    account = pr25.customer()
    first_image = "https://example.com/first-wishlist.jpg"
    second_image = "https://example.com/second-wishlist.jpg"
    single_price = pr25.product(variants=(("M", 350_000, 3, "ACTIVE"),), images=((1, first_image),))
    multiple_prices = pr25.product(
        variants=(("M", 450_000, 3, "ACTIVE"), ("L", 250_000, 3, "ACTIVE"), ("S", 100_000, 0, "INACTIVE")),
        images=((1, second_image),),
    )
    first, second = sorted((single_price, multiple_prices), key=lambda product: product.key)
    browser = pr25.client(account)
    for product in (first, second):
        assert browser.put(product.wishlist_url, headers=pr25.origin).status_code == 200

    response = browser.get(_PAGE, headers=_HTML)
    assert response.status_code == 200
    html = response.text
    assert html.index(f"<h2>{second.name}</h2>") < html.index(f"<h2>{first.name}</h2>")
    assert f'src="{first_image}"' in html
    assert f'src="{second_image}"' in html
    assert "350.000₫" in html
    assert "Từ " in html and "250.000₫" in html
    assert "100.000₫" not in html


# UC-38 AC-6: Danh sách rỗng
def test_uc38_ac6_wishlist_page_empty(pr25):
    response = pr25.client(pr25.customer()).get(_PAGE, headers=_HTML)
    assert response.status_code == 200
    assert "Bạn chưa có sản phẩm yêu thích" in response.text
    assert 'data-wishlist-empty hidden' not in response.text


# UC-38 AC-7: Sản phẩm ngừng bán trong danh sách
def test_uc38_ac7_wishlist_page_discontinued_grey(pr25):
    account = pr25.customer()
    product = pr25.product(variants=(("M", 350_000, 5, "ACTIVE"),))
    pr25.seed_like(account, product)
    pr25.sql("UPDATE catalog.product SET product_status = 'INACTIVE' WHERE product_key = $1", product.key)
    browser = pr25.client(account)

    response = browser.get(_PAGE, headers=_HTML)
    assert response.status_code == 200
    assert "wishlist-card--unavailable" in response.text
    assert "Ngừng bán" in response.text
    assert f'href="{product.url}"' not in response.text
    assert f'data-wishlist-remove="{product.wishlist_url}"' in response.text
    assert browser.delete(product.wishlist_url, headers=pr25.origin).status_code == 200
    assert not pr25.wishlist(account, product)


# UC-38 AC-8: Danh sách riêng theo tài khoản
def test_uc38_ac8_wishlist_page_scoped(pr25):
    owner, other = pr25.customer(), pr25.customer()
    product = pr25.product(variants=(("M", 350_000, 5, "ACTIVE"),))
    pr25.seed_like(owner, product)

    response = pr25.client(other).get(_PAGE, headers=_HTML)
    assert response.status_code == 200
    assert product.name not in response.text
    assert "Bạn chưa có sản phẩm yêu thích" in response.text


# UC-38 AC-11: Sản phẩm hết hàng trong danh sách
def test_uc38_ac11_wishlist_page_out_of_stock_grey(pr25):
    account = pr25.customer()
    product = pr25.product(variants=(("M", 350_000, 0, "ACTIVE"), ("L", 450_000, 5, "INACTIVE")))
    pr25.seed_like(account, product)
    browser = pr25.client(account)

    response = browser.get(_PAGE, headers=_HTML)
    assert response.status_code == 200
    assert "wishlist-card--unavailable" in response.text
    assert "Hết hàng" in response.text
    assert f'href="{product.url}"' in response.text
    assert f'data-wishlist-remove="{product.wishlist_url}"' in response.text
    assert browser.get(product.url, headers=_HTML).status_code == 200
    assert browser.delete(product.wishlist_url, headers=pr25.origin).status_code == 200
    assert not pr25.wishlist(account, product)
