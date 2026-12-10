from uuid import uuid4


SEARCH = "/api/v1/catalog/search"


# UC-10 AC-33: Duyệt một danh mục bằng tên trên trang tìm kiếm
def test_uc10_ac33_category_via_search_query(pr25, catalog_product):
    word = uuid4().hex
    category = f"Áo bơi {word}"
    match = catalog_product(f"{word} A", category, "Nữ")
    catalog_product(f"{word} B", f"Bikini {word}", "Nữ")

    response = pr25.client().get(SEARCH, params={"category": category})
    assert response.status_code == 200
    assert [item.product_id for item in response.context["items"]] == [match.id]
    assert f'name="category" value="{category}" checked' in response.text


# UC-10 AC-17: Tên danh mục không tồn tại bị bỏ qua
def test_uc10_ac17_unknown_category_ignored(pr25, catalog_product):
    word = uuid4().hex
    first = catalog_product(f"{word} A", f"Bikini {word}", "Nữ")
    second = catalog_product(f"{word} B", f"Áo bơi {word}", "Nữ")
    catalog_product(f"{word} C", f"Áo bơi {word}", "Nam")

    response = pr25.client().get(SEARCH, params={"q": word, "category": f"Lạ {word}", "gender": "Nữ"})
    assert response.status_code == 200
    assert {item.product_id for item in response.context["items"]} == {first.id, second.id}


# UC-11 AC-24: Chọn nhiều bộ sưu tập và kết hợp với danh mục
def test_uc11_ac24_multi_collection_filter(pr25, catalog_product):
    word = uuid4().hex
    summer, resort = f"Hè {word}", f"Nghỉ dưỡng {word}"
    category = f"Bikini {word}"
    first = catalog_product(f"{word} A", category, "Nữ", collections=(summer,))
    second = catalog_product(f"{word} B", category, "Nữ", collections=(resort,))
    both = catalog_product(f"{word} C", category, "Nữ", collections=(summer, resort))
    catalog_product(f"{word} D", category, "Nữ")
    other = catalog_product(f"{word} E", f"Áo bơi {word}", "Nữ", collections=(summer,))
    client = pr25.client()
    filters = [("q", word), ("collection", summer), ("collection", resort)]

    union = client.get(SEARCH, params=filters)
    assert union.status_code == 200
    assert union.context["total"] == 4
    assert {item.product_id for item in union.context["items"]} == {first.id, second.id, both.id, other.id}

    intersection = client.get(SEARCH, params=[*filters, ("category", category)])
    assert intersection.status_code == 200
    assert intersection.context["total"] == 3
    assert {item.product_id for item in intersection.context["items"]} == {first.id, second.id, both.id}


# UC-10 AC-34: Menu Danh mục
def test_uc10_ac34_menu_lists_all_categories(pr25):
    from urllib.parse import parse_qs, urlsplit

    empty = f"Danh mục trống {uuid4().hex}"
    key = pr25.sql(
        "INSERT INTO catalog.category (category_name, category_size_type) VALUES ($1, 'FREE') RETURNING category_key",
        empty,
    )[0][0]
    try:
        client = pr25.client()
        home = client.get("/", headers={"Accept": "text/html"})
        assert home.status_code == 200
        assert 'aria-controls="category-menu">Danh mục</button>' in home.text
        assert f'class="store-mega-menu__all" href="{SEARCH}">Tất cả' in home.text
        assert 'aria-label="Xem chân vịt"' in home.text and 'category=Ch%C3%A2n+v%E1%BB%8Bt' in home.text
        response = client.get("/api/v1/catalog/navigation")
        assert response.status_code == 200
        items = response.json()["danh-muc"]
        expected = pr25.sql("SELECT category_name FROM catalog.category ORDER BY category_name, category_key")
        assert [item["name"] for item in items] == [row[0] for row in expected]
        assert empty in {item["name"] for item in items}
        for item in items:
            url = urlsplit(item["url"])
            assert url.path == SEARCH
            assert parse_qs(url.query) == {"category": [item["name"]]}
    finally:
        pr25.sql("DELETE FROM catalog.category WHERE category_key = $1", key)
