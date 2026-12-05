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


# UC-10 AC-34: Duyệt nhóm phụ kiện trên trang tìm kiếm
def test_uc10_ac34_accessory_group_filter(pr25, catalog_product):
    word = uuid4().hex
    match = catalog_product(f"Chân vịt {word}", "Phụ kiện", "Nữ")
    other_group = catalog_product(f"Kính bơi {word}", "Phụ kiện", "Nữ")
    catalog_product(f"Chân vịt {word} ngoài danh mục", f"Đồ bơi {word}", "Nữ")
    client = pr25.client()

    response = client.get(SEARCH, params={"q": word, "category": "Phụ kiện", "group": "chan-vit"})
    assert response.status_code == 200
    assert [item.product_id for item in response.context["items"]] == [match.id]
    assert 'name="group" value="chan-vit" checked' in response.text

    unknown = client.get(SEARCH, params={"q": word, "category": "Phụ kiện", "group": "khong-co"})
    assert unknown.status_code == 200
    assert {item.product_id for item in unknown.context["items"]} == {match.id, other_group.id}
