from uuid import uuid4

import pytest


SEARCH = "/api/v1/catalog/search"


@pytest.fixture
def category_products(catalog_product):
    word = uuid4().hex
    first = catalog_product(f"{word} A", f"{word} Danh mục A", "Nữ", price=200_000)
    second = catalog_product(f"{word} B", f"{word} Danh mục B", "Nữ", price=300_000)
    third = catalog_product(f"{word} C", f"{word} Danh mục C", "Nữ", price=400_000)
    other_gender = catalog_product(f"{word} D", f"{word} Danh mục B", "Nam")
    return word, first, second, third, other_gender


# UC-11 AC-22: Chọn nhiều danh mục và kết hợp với tiêu chí khác
def test_uc11_ac22_multi_category_filter(pr25, category_products):
    word, first, second, third, other_gender = category_products
    response = pr25.client().get(SEARCH, params=[
        ("q", word), ("gender", "Nữ"),
        ("category", f"{word} Danh mục A"), ("category", f"{word} Danh mục B"),
    ])
    assert response.status_code == 200
    assert response.context["total"] == 2
    assert {item.product_id for item in response.context["items"]} == {first.id, second.id}
    assert response.context["price_filter"] == {"min": 200_000, "max": 300_000}
    assert f'href="{first.url}"' in response.text
    assert f'href="{second.url}"' in response.text
    assert f'href="{third.url}"' not in response.text
    assert f'href="{other_gender.url}"' not in response.text


# UC-11 AC-23: Bỏ chọn hết danh mục
def test_uc11_ac23_uncheck_all_categories_shows_all(pr25, category_products):
    word, first, second, third, other_gender = category_products
    client = pr25.client()
    filters = {"q": word, "gender": "Nữ"}
    selected = client.get(SEARCH, params=filters | {"category": f"{word} Danh mục A"})
    assert selected.status_code == 200
    assert {item.product_id for item in selected.context["items"]} == {first.id}

    cleared = client.get(SEARCH, params=filters)
    assert cleared.status_code == 200
    assert cleared.context["page"] == 1
    assert cleared.context["total"] == 3
    assert {item.product_id for item in cleared.context["items"]} == {first.id, second.id, third.id}
    assert f'href="{other_gender.url}"' not in cleared.text
