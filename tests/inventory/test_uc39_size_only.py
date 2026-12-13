"""UC-39 AC-1/2/4/9: dữ liệu tồn kho hiện hành trên portal Nhân viên."""

import re
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest


PATH = "/portal/inventory/stock"


def stock_rows(response):
    return re.findall(
        r'<td class="table-product">([^<]+)</td><td>([^<]+)</td><td class="numeric quantity [^"]*">(\d+)</td>',
        response.text,
    )


def test_uc39_ac1_ac2_ac4_stock_page_includes_zero_and_inactive(inventory):
    product = inventory.product(status="INACTIVE", variants=[
        ("M", 100_000, 30),
        ("L", 100_000, 0),
    ])
    path = "/portal/inventory/stock"
    response = inventory.staff_client().get(path, params={"q": product.id.lower()})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert "HX-Request" in response.headers["Vary"]
    assert not re.search(r"<th[^>]*>Màu</th>", response.text)
    for size, stock in (("M", 30), ("L", 0)):
        assert re.search(
            rf'<td[^>]*>Sobie Test {product.id}</td>\s*<td[^>]*>{size}</td>\s*<td[^>]*>{stock}</td>',
            response.text,
        )
    assert "Tồn kho thấp" in response.text
    assert inventory.guest().get(path).status_code == 303


# UC-39 AC-3: Lọc theo danh mục
def test_uc39_ac3_filters_variants_by_category_membership(inventory):
    product = inventory.product(variants=[("M", 250_000, 0)])
    other_category = inventory.product(variants=[("M", 250_000, 0)])
    category = inventory.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Set bikini'")[0][0]
    inventory.sql("UPDATE catalog.product SET product_category_key = $2 WHERE product_key = $1", product.key, category)
    client = inventory.staff_client()
    response = client.get("/portal/inventory/stock", params={"category_key": str(category), "q": "Sobie Test"})
    assert response.status_code == 200
    assert response.text.count(product.name) == 1
    assert other_category.name not in response.text


@pytest.mark.parametrize("keyword", [
    "name", "code", "partial_code", "missing", "%", "_", "\\", "accent", "word", "plain_word", "partial_word", "regex",
])
def test_uc39_ac2_ac5_ac12_ac21_searches_name_or_code(inventory, keyword):
    product = inventory.product(variants=[("M", 100_000, 3), ("L", 100_000, 0)])
    other = inventory.product(variants=[("M", 100_000, 10)])
    inventory.sql("UPDATE catalog.product SET product_name = $2 WHERE product_key = $1", product.key, "Áo bơi UC39")
    other_name = "Quần bơi kín đáo UC390"
    inventory.sql("UPDATE catalog.product SET product_name = $2 WHERE product_key = $1", other.key, other_name)
    term = {
        "name": " bƠi uc39 ", "code": f" {product.id.lower()} ", "partial_code": product.id[3:],
        "missing": "không có UC39", "%": "%", "_": "_", "\\": "\\", "accent": "boi uc39",
        "word": " ÁO ", "plain_word": "AO", "partial_word": "UC3", "regex": ".*",
    }[keyword]
    response = inventory.staff_client().get(PATH, params={"q": term, "category_key": str(product.category_key)})
    assert response.status_code == 200
    rows = stock_rows(response)
    if keyword in {"name", "code", "partial_code", "accent", "word", "plain_word"}:
        assert rows == [("Áo bơi UC39", "M", "3"), ("Áo bơi UC39", "L", "0")]
    else:
        assert not rows
        assert "Không tìm thấy biến thể" in response.text
    assert other_name not in response.text


@pytest.mark.parametrize("term", ["ao", "(boi)", "boi", "UC39+"])
def test_uc39_ac12_matches_whole_words_next_to_literal_punctuation(inventory, term):
    product = inventory.product(variants=[("M", 100_000, 1)])
    name = "Áo (bơi) UC39+"
    inventory.sql("UPDATE catalog.product SET product_name = $2 WHERE product_key = $1", product.key, name)
    response = inventory.staff_client().get(PATH, params={"q": term, "category_key": str(product.category_key)})
    assert response.status_code == 200
    assert stock_rows(response) == [(name, "M", "1")]


@pytest.mark.parametrize("sort", ["name_asc", "name_desc", "quantity_desc", "quantity_asc"])
def test_uc39_ac22_ac23_sorting_and_pagination(inventory, sort):
    expected = []
    for name, quantity in [("B", 2), ("A", 9), ("C", 0)]:
        product = inventory.product(variants=[(f"UC39{n}", 100_000, quantity) for n in range(8)])
        product_name = f"UC39 sort {name}"
        inventory.sql("UPDATE catalog.product SET product_name = $2 WHERE product_key = $1", product.key, product_name)
        expected.extend((product_name, f"UC39{n}", str(quantity)) for n in range(8))
    if sort.startswith("name_"):
        expected.sort(key=lambda row: row[0], reverse=sort == "name_desc")
    else:
        expected.sort(key=lambda row: (int(row[2]) * (-1 if sort == "quantity_desc" else 1), row[0]))
    client = inventory.staff_client()
    params = {"q": "UC39 sort", "sort": sort, "category_key": str(product.category_key)}
    first = client.get(PATH, params=params)
    second = client.get(PATH, params=params | {"page": 2})
    assert first.status_code == second.status_code == 200
    assert stock_rows(first) == expected[:20]
    assert stock_rows(second) == expected[20:]
    assert f'q=UC39+sort&amp;sort={sort}&amp;category_key={product.category_key}&amp;page=2' in first.text
    assert f'value="{sort}" selected' in second.text
    form = re.search(r'<form class="toolbar".*?</form>', second.text, re.S).group()
    assert f'action="{PATH}"' in form
    assert 'name="page"' not in form
    assert f'href="{PATH}?mode=list">Xóa bộ lọc' in second.text


def test_uc39_ac21_combines_product_code_with_category(inventory):
    product = inventory.product(variants=[("M", 100_000, 7)])
    category = inventory.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Set bikini'")[0][0]
    client = inventory.staff_client()
    response = client.get(PATH, params={"q": product.id, "category_key": str(category)})
    assert response.status_code == 200
    assert not stock_rows(response)
    response = client.get(PATH, params={"q": product.id, "category_key": str(product.category_key)})
    assert stock_rows(response) == [(product.name, "M", "7")]


@pytest.mark.parametrize("low_stock", [True, False])
@pytest.mark.parametrize("by_code", [True, False])
def test_uc39_ac24_low_stock_boundaries_with_search_and_category(inventory, low_stock, by_code):
    product = inventory.product(variants=[("M", 100_000, 0), ("L", 100_000, 3), ("XL", 100_000, 5), ("XXL", 100_000, 6)])
    response = inventory.staff_client().get(PATH, params={
        "q": product.id if by_code else product.name, "category_key": str(product.category_key), "low_stock": low_stock,
    })
    assert response.status_code == 200
    expected = [(product.name, "M", "0"), (product.name, "L", "3"), (product.name, "XL", "5")]
    assert stock_rows(response) == expected + ([] if low_stock else [(product.name, "XXL", "6")])


def test_uc39_ac24_low_stock_is_filtered_before_pagination(inventory):
    product = inventory.product(variants=[(f"LOW{n}", 100_000, n % 6) for n in range(21)] + [("HIGH", 100_000, 6)])
    client = inventory.staff_client()
    params = {"q": product.id, "category_key": str(product.category_key), "sort": "quantity_desc", "low_stock": "true"}
    first = client.get(PATH, params=params)
    second = client.get(PATH, params=params | {"page": 2})
    assert first.status_code == second.status_code == 200
    first_rows, second_rows = stock_rows(first), stock_rows(second)
    assert len(first_rows) == 20 and len(second_rows) == 1
    rows = first_rows + second_rows
    assert len({row[1] for row in rows}) == 21
    quantities = [int(row[2]) for row in rows]
    assert quantities == sorted(quantities, reverse=True)
    assert min(quantities) == 0 and max(quantities) == 5
    assert "low_stock=true&amp;page=2" in first.text
    assert re.search(r'id="stock-low"[^>]*checked', second.text)


def test_uc39_ac24_low_stock_empty_state(inventory):
    product = inventory.product(variants=[("M", 100_000, 6)])
    response = inventory.staff_client().get(PATH, params={"q": product.id, "low_stock": "true"})
    assert response.status_code == 200
    assert not stock_rows(response)
    assert "Không tìm thấy biến thể" in response.text
    assert re.search(r'id="stock-low"[^>]*checked', response.text)


def test_uc39_ac23_browser_submits_filters_from_second_page(inventory, live_server, browser_type_launch_args):
    from playwright.sync_api import expect, sync_playwright

    product = inventory.product(variants=[(f"UC39{n}", 100_000, n) for n in range(21)])
    inventory.sql("UPDATE catalog.product SET product_name = $2 WHERE product_key = $1", product.key, "Áo bơi UC39 browser")
    token = inventory.staff_client().cookies["portal_session"]
    params = {"q": "UC39 browser", "category_key": str(product.category_key), "sort": "quantity_asc", "page": 2}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**(browser_type_launch_args | {"channel": "msedge"}))
        try:
            page = browser.new_page()
            page.context.add_cookies([{"name": "portal_session", "value": token, "url": live_server}])
            page.route(re.compile(r"^https://"), lambda route: route.abort())
            assert page.goto(f"{live_server}{PATH}?{urlencode(params)}").status == 200
            expect(page.locator(".table-product")).to_have_count(1)
            page.get_by_label("Tên hoặc mã sản phẩm").fill(product.id.lower())
            page.get_by_label("Sắp xếp").select_option("quantity_desc")
            expect(page.locator(".table-product")).to_have_count(20)
            expect(page.locator("td.quantity").first).to_have_text("20")
            query = parse_qs(urlsplit(page.url).query)
            assert query == {"q": [product.id.lower()], "category_key": [str(product.category_key)], "sort": ["quantity_desc"]}
            page.get_by_role("link", name="Trang sau").click()
            page.wait_for_load_state()
            expect(page.locator("td.quantity")).to_have_text("0")
            assert parse_qs(urlsplit(page.url).query) == query | {"page": ["2"]}
            page.get_by_label("Danh mục", exact=True).select_option("")
            expect(page.locator(".table-product")).to_have_count(20)
            expect(page.locator("td.quantity").first).to_have_text("20")
            assert parse_qs(urlsplit(page.url).query) == {"q": [product.id.lower()], "sort": ["quantity_desc"]}
            page.wait_for_load_state()
            page.get_by_role("checkbox", name="Chỉ xem tồn kho thấp").check()
            expect(page.locator(".table-product")).to_have_count(6)
            expect(page.locator("td.quantity").first).to_have_text("5")
            assert parse_qs(urlsplit(page.url).query) == {
                "q": [product.id.lower()], "sort": ["quantity_desc"], "low_stock": ["true"],
            }
            page.wait_for_load_state()
            page.get_by_role("checkbox", name="Chỉ xem tồn kho thấp").uncheck()
            expect(page.locator(".table-product")).to_have_count(20)
            expect(page.locator("td.quantity").first).to_have_text("20")
            page.get_by_role("link", name="Xóa bộ lọc").click()
            expect(page.get_by_label("Sắp xếp")).to_have_value("name_asc")
            expect(page.get_by_label("Tên hoặc mã sản phẩm")).to_have_value("")
            expect(page.get_by_role("checkbox", name="Chỉ xem tồn kho thấp")).not_to_be_checked()
        finally:
            browser.close()



def test_uc39_product_view_preserves_all_sizes_when_filtering(inventory):
    product = inventory.product(variants=[("M", 100_000, 0), ("S", 100_000, 5), ("L", 100_000, 12)])
    client = inventory.staff_client()
    assert 'class="stock-master"' in client.get(PATH).text
    params = {"mode": "products", "q": product.id, "status": "empty"}
    response = client.get(PATH, params=params)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.text.count('aria-controls="sizes-') == 1
    assert "<strong>17 <small>chiếc</small>" in response.text
    assert re.findall(r'<td><b>([^<]+)</b></td>', response.text) == ["S", "M", "L"]
    for level in range(3):
        assert response.text.count(f'stock-level level-{level}') == 1
    assert "Không tìm thấy biến thể" in client.get(PATH, params=params | {"q": "impossible-uc39-zz"}).text
