import re
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from app.modules.promotion import facade as promotion


IMAGES = tuple(f"https://example.com/product-{number}.jpg" for number in (1, 2, 3))


# UC-12 AC-1: Hiển thị thông tin ban đầu của sản phẩm
def test_uc12_ac1_initial_product_detail(pr25):
    product = pr25.product(
        variants=(("M", 320_000, 5), ("S", 300_000, 5)),
        images=tuple(enumerate(IMAGES, 1)),
    )
    response = pr25.client().get(product.url)
    data = pr25.page_data(response)
    assert f'<h1 id="title">{product.name}</h1>' in response.text
    assert product.description in response.text
    assert data["images"] == list(IMAGES)
    assert [(variant["label"], variant["price"]) for variant in data["variants"]] == [
        ("S", 300_000), ("M", 320_000),
    ]
    assert (data["minimumPrice"], data["maximumPrice"]) == (300_000, 320_000)
    sizes_markup = re.search(r'<div\b[^>]*\bid="sizes"[^>]*>(.*?)</div>', response.text, re.S)
    assert sizes_markup is not None
    assert 'aria-pressed="true"' not in sizes_markup[1]


# UC-12 AC-2: Bảng size theo giới tính
def test_uc12_ac2_size_guide_by_gender(pr25, catalog_product):
    women = catalog_product("Áo bơi UC12 nữ", "Đồ bơi UC12", "Nữ")
    wetsuit = catalog_product("Wetsuit UC12 nữ", "Wetsuit UC12", "Nữ")
    men = catalog_product("Áo bơi UC12 nam", "Đồ bơi UC12", "Nam")
    kids = catalog_product("Áo bơi UC12 trẻ em", "Đồ bơi UC12", "Trẻ em", size="2XL")
    fins = catalog_product("Chân vịt UC12", "Chân vịt", "Unisex")
    goggles = catalog_product("Kính bơi UC12", "Kính bơi", "Unisex", size="Free size")
    client = pr25.client()

    def guide_markup(item, tag):
        response = client.get(item.url)
        assert response.status_code == 200
        assert f'<span class="detail-tag">{tag}</span>' in response.text
        return re.search(r'<table\b[^>]*id="guide-table"[^>]*>(.*?)</table>', response.text, re.S)[1]

    womens_table = guide_markup(women, "FIT-WOMAN")
    assert "Vòng 3 (cm)" in womens_table
    assert guide_markup(wetsuit, "FIT-WOMAN") == womens_table
    assert "Vòng ngực (cm)" in guide_markup(men, "FIT-MAN")
    assert "132–140" in guide_markup(kids, "FIT-KIDS")
    assert "Chiều dài chân vịt (mm)" in guide_markup(fins, "FIT-FIN · SHORT SILICONE FIN")

    response = client.get(goggles.url)
    assert response.status_code == 200
    assert 'id="guide-table"' not in response.text
    assert 'id="size-tab"' not in response.text


# UC-12 AC-3: Bộ ảnh hiển thị theo thứ tự
def test_uc12_ac3_gallery_order_and_hero_image(pr25):
    product = pr25.product(images=((3, IMAGES[2]), (1, IMAGES[0]), (2, IMAGES[1])))
    response = pr25.client().get(product.url)
    assert pr25.page_data(response)["images"] == list(IMAGES)
    assert f'<img id="hero" src="{IMAGES[0]}"' in response.text


@pytest.fixture
def ten_percent_promotion(monkeypatch):
    discounts = {}

    async def product_promotions(_db, product_keys):
        return {key: discounts[key] for key in product_keys if key in discounts}

    monkeypatch.setattr(promotion, "product_promotions_for_products", product_promotions)

    def apply(product):
        discounts[product.key] = {"discount_percentage": Decimal("10")}

    return apply


# UC-12 AC-7: Hiển thị khoảng giá ban đầu khi có khuyến mãi theo sản phẩm
def test_uc12_ac7_initial_promotion_price_range(pr25, ten_percent_promotion):
    product = pr25.product(variants=(("S", 300_000, 5), ("M", 320_000, 5)))
    ten_percent_promotion(product)
    response = pr25.client().get(product.url)
    data = pr25.page_data(response)
    assert (data["minimumSalePrice"], data["maximumSalePrice"]) == (270_000, 288_000)
    assert '<span id="current-price">270.000₫ – 288.000₫</span>' in response.text
    assert '<del id="original-price">300.000₫ – 320.000₫</del>' in response.text
    assert 'home-card__badge--sale">-10%</span>' in response.text


# UC-12 AC-8: Hiển thị đơn giá sau khuyến mãi khi chọn size cụ thể
def test_uc12_ac8_selected_size_promotion_price(pr25, ten_percent_promotion, live_server, browser_type_launch_args):
    product = pr25.product(variants=(("S", 300_000, 5), ("M", 320_000, 5)))
    ten_percent_promotion(product)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**(browser_type_launch_args | {"channel": "msedge"}))
        try:
            page = browser.new_page()
            assert page.goto(live_server + product.url, wait_until="domcontentloaded").status == 200
            page.locator("#sizes").get_by_role("button", name="M", exact=True).click()
            expect(page.locator("#current-price")).to_have_text("288.000₫")
            expect(page.locator("del#original-price")).to_have_text("320.000₫")
            expect(page.locator("#discount-badge")).to_have_text("-10%")
        finally:
            browser.close()


# UC-12 AC-17: Khách hàng đã thích sản phẩm khi mở trang chi tiết
def test_uc12_ac17_saved_product_is_pressed(pr25):
    account = pr25.customer()
    product = pr25.product()
    pr25.seed_like(account, product)
    response = pr25.client(account).get(product.url)
    assert pr25.page_data(response)["liked"] is True
    assert re.search(r'<button\b[^>]*id="wishlist-button"[^>]*aria-pressed="true"', response.text)


# UC-12 AC-19: Khách vãng lai bấm nút thả tim và quay lại trang sau khi đăng nhập
def test_uc12_ac19_guest_login_url_targets_product(pr25):
    product = pr25.product()
    browser = pr25.client()
    response = browser.get(product.url)
    data = pr25.page_data(response)
    login = urlsplit(data["loginUrl"])
    assert not login.scheme and not login.netloc
    assert login.path == "/login"
    assert parse_qs(login.query) == {"return_url": [product.url]}
    assert data["liked"] is False and data["isCustomer"] is False
    assert data["wishlistUrl"] == product.wishlist_url
    assert browser.get(data["loginUrl"]).status_code == 200


@pytest.mark.parametrize("inactive", [True, False], ids=["inactive", "missing"])
# UC-12 AC-20: Sản phẩm không tồn tại hoặc Ngừng bán
def test_uc12_ac20_unavailable_product_renders_html_404(pr25, inactive):
    url = pr25.product(status="INACTIVE").url if inactive else f"/products/{pr25.next_product_id()}"
    response = pr25.client().get(url)
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")
    assert "Không tìm thấy sản phẩm" in response.text


# UC-12 AC-22: Tính khoảng giá ban đầu trên tập biến thể có giá hợp lệ
def test_uc12_ac22_price_range_uses_priced_sizes(pr25, ten_percent_promotion):
    product = pr25.product(variants=(
        ("S", None, 5), ("M", 200_000, 0),
        ("L", 250_000, 10), ("XL", None, 5),
    ))
    ten_percent_promotion(product)
    data = pr25.page_data(pr25.client().get(product.url))
    assert (data["minimumPrice"], data["maximumPrice"]) == (200_000, 250_000)
    assert (data["minimumSalePrice"], data["maximumSalePrice"]) == (180_000, 225_000)
    assert {variant["label"]: variant["price"] for variant in data["variants"]} == {
        "S": None, "M": 200_000, "L": 250_000, "XL": None,
    }
    assert next(variant for variant in data["variants"] if variant["label"] == "M")["stockQuantity"] == 0
    assert {variant["label"]: variant["salePrice"] for variant in data["variants"]} == {
        "S": None, "M": 180_000, "L": 225_000, "XL": None,
    }


# UC-12 AC-23: Truy cập URL trực tiếp của sản phẩm cha ACTIVE nhưng không có biến thể hợp lệ
def test_uc12_ac23_detail_without_sellable_variants(pr25):
    product = pr25.product(
        variants=(("S", None, 5), ("M", None, 5)),
        images=((1, IMAGES[0]),),
    )
    response = pr25.client().get(product.url)
    data = pr25.page_data(response)
    assert product.name in response.text and product.description in response.text
    assert f'<img id="hero" src="{IMAGES[0]}"' in response.text
    assert data["minimumPrice"] is None and data["maximumPrice"] is None
    assert [variant["price"] for variant in data["variants"]] == [None, None]
    assert re.search(r'<p class="price" id="price">\s*</p>', response.text)

# UC-12 AC-BUDGET
def test_uc12_ac_budget_per_size(pr25, monkeypatch, live_server):
    from app.modules.promotion import facade as promotion

    product = pr25.product(variants=(("S", 20_000, 1), ("L", 40_000, 1)))

    async def discounts(db, keys):
        return {product.key: {"discount_percentage": Decimal(50), "campaign_remaining_budget": 10_000}}

    monkeypatch.setattr(promotion, "product_promotions_for_products", discounts)
    response = pr25.client().get(product.url)
    data = pr25.page_data(response)
    assert data["minimumSalePrice"] is None
    assert "Giảm theo size" in response.text
    assert {v["label"]: v["salePrice"] for v in data["variants"]} == {"S": 10_000, "L": None}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            page = browser.new_page()
            page.goto(live_server + product.url, wait_until="domcontentloaded")
            for size, price in (("S", "10.000₫"), ("L", "40.000₫"), ("S", "10.000₫")):
                page.locator("#sizes").get_by_role("button", name=size, exact=True).click()
                expect(page.locator("#current-price")).to_have_text(price)
                if size == "L":
                    expect(page.locator("#discount-badge")).to_be_hidden()
                    expect(page.locator("#original-price")).to_be_hidden()
                else:
                    expect(page.locator("#discount-badge")).to_be_visible()
                    expect(page.locator("#discount-badge")).to_have_text("-50%")
                    expect(page.locator("#original-price")).to_be_visible()
        finally:
            browser.close()
