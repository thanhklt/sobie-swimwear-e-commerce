import re
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.modules.catalog import cache
from app.modules.catalog.repository import variants as catalog_repository


PRODUCTS = "/portal/catalog/products"
PRICES = {"S": 300_000, "M": 320_000}


def size_keys(pr25):
    return {name: str(key) for name, key in pr25.sql(
        "SELECT size_name, size_key FROM catalog.size WHERE size_name IN ('S', 'M', 'L', 'Free size')",
    )}


def product_form(pr25):
    gender = pr25.sql("SELECT gender_key FROM catalog.gender WHERE gender_name = 'Nữ'")[0][0]
    sizes = size_keys(pr25)
    category = pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Áo bơi'")[0][0]
    return {
        "name": f"Áo bơi {uuid4().hex}", "gender_key": str(gender), "category_key": str(category),
        "size_key": [sizes[name] for name in PRICES],
        **{f"sell_price_{sizes[name]}": str(price) for name, price in PRICES.items()},
    }


# UC-14 AC-21: Tạo sản phẩm với một danh mục và nhiều size
def test_uc14_ac21_creates_initial_variants(pr25):
    data = product_form(pr25)
    client = pr25.staff_client()
    page = client.get(f"{PRODUCTS}/new")
    assert page.status_code == 200
    assert 'name="category_key"' in page.text and 'name="collection_key"' not in page.text
    options = client.get(f"{PRODUCTS}/new/sizes", params={"category_key": data["category_key"]})
    assert options.status_code == 200
    for size_key in data["size_key"]:
        assert f'name="sell_price_{size_key}"' in options.text
    blank = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data={**data, "size_key": []})
    assert blank.status_code == 400 and "Vui lòng chọn ít nhất một size" in blank.text
    assert blank.text.count("Vui lòng chọn ít nhất một size") == 1
    response = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 303, response.text
    key, product_id, status, category = pr25.sql("""
        SELECT product_key, product_id, product_status, product_category_key FROM catalog.product WHERE product_name = $1
    """, data["name"])[0]
    try:
        assert status == "INACTIVE"
        rows = pr25.sql("""
            SELECT variant_id, variant_sell_price, variant_quantity, variant_cost_price
            FROM catalog.variant WHERE variant_product_key = $1 ORDER BY variant_id
        """, key)
        assert [tuple(row) for row in rows] == [
            (f"{product_id}-M", PRICES["M"], 0, 0), (f"{product_id}-S", PRICES["S"], 0, 0),
        ]
        assert str(category) == data["category_key"]
        assert not pr25.sql("SELECT 1 FROM catalog.product_collection WHERE product_collection_product_key = $1", key)
        assert client.get(response.headers["location"]).status_code == 200
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", key)
        pr25.sql("DELETE FROM catalog.product WHERE product_key = $1", key)


# UC-14 AC-32: Tạo sản phẩm và biến thể nguyên tử
def test_uc14_ac32_rolls_back_product_and_variants(pr25, monkeypatch):
    inserted = []

    async def fail_second_variant(db, variants):
        db.add(variants[0])
        await db.flush()
        inserted.append(variants[0].variant_key)
        raise SQLAlchemyError("variant insert failed")

    invalidate = AsyncMock()
    monkeypatch.setattr(catalog_repository, "create_variants", fail_second_variant)
    monkeypatch.setattr(cache, "invalidate", invalidate)
    data = product_form(pr25)
    response = pr25.staff_client().post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 503 and "vui lòng thử lại" in response.text
    assert len(inserted) == 1
    assert not pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_key = $1", inserted[0])
    assert not pr25.sql("SELECT 1 FROM catalog.product WHERE product_name = $1", data["name"])
    invalidate.assert_not_awaited()


# UC-14 AC-7–9: Đổi trạng thái độc lập với dữ liệu bán hàng.
def test_uc14_ac7_ac8_ac9_activation_without_catalog_requirements(pr25):
    client = pr25.staff_client()
    products = (
        pr25.product(status="INACTIVE"),
        pr25.product(status="INACTIVE", variants=(("M", None, 0),)),
    )
    for product in products:
        response = client.post(
            f"{PRODUCTS}/{product.key}/status", headers=pr25.origin, data={"status": "ACTIVE"},
        )
        assert response.status_code == 303, response.text
        assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "ACTIVE"


# UC-14 AC-16 và UC-15 AC-14: Portal không xóa sản phẩm hoặc biến thể đã tạo.
def test_uc14_ac16_catalog_delete_actions_are_unavailable(pr25):
    client = pr25.staff_client()
    product = pr25.product(variants=(("M", 250_000, 0),))
    variant_key = product.sizes["M"]
    url = f"{PRODUCTS}/{product.key}"
    edit = client.get(url + "/edit")
    assert edit.status_code == 200
    assert url + "/delete" not in edit.text
    assert f"{url}/variants/{variant_key}/delete" not in edit.text
    for path in (f"{url}/delete", f"{url}/variants/{variant_key}/delete"):
        response = client.post(path, headers=pr25.origin, data={"confirm": "yes"})
        assert response.status_code == 404
    assert pr25.sql("SELECT 1 FROM catalog.product WHERE product_key = $1", product.key)
    assert pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_key = $1", variant_key)


# UC-14 AC-36: Tải và kiểm tra size theo danh mục
def test_uc14_ac36_requires_category_and_rejects_other_size_types(pr25):
    data = product_form(pr25)
    client = pr25.staff_client()
    shoes = pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Giày đi biển'")[0][0]
    for key, expected in [(data["category_key"], ["XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL"]),
                          (str(shoes), [str(size) for size in range(36, 45)])]:
        response = client.get(f"{PRODUCTS}/new/sizes", params={"category_key": key})
        assert response.status_code == 200
        assert re.findall(
            r'<div class="product-size-row">\s*<label><input[^>]*name="size_key"[^>]*>([^<]+)</label>',
            response.text,
        ) == expected
    for category in ("", str(shoes)):
        response = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data={**data, "category_key": category})
        assert response.status_code == 400, response.text
        assert not pr25.sql("SELECT 1 FROM catalog.product WHERE product_name = $1", data["name"])


# UC-14 AC-37: Tạo sản phẩm Free size
def test_uc14_ac37_creates_one_free_size_variant(pr25):
    data = product_form(pr25)
    data.pop("size_key")
    data["category_key"] = str(pr25.sql(
        "SELECT category_key FROM catalog.category WHERE category_name = 'Kính bơi'",
    )[0][0])
    client = pr25.staff_client()
    options = client.get(f"{PRODUCTS}/new/sizes", params={"category_key": data["category_key"]})
    assert options.status_code == 200 and "Free size" in options.text
    assert 'name="size_key"' not in options.text
    price_field = f"sell_price_{size_keys(pr25)['Free size']}"
    assert f'name="{price_field}"' in options.text
    missing = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert missing.status_code == 400
    assert "Giá bán là bắt buộc" in missing.text
    assert not pr25.sql("SELECT 1 FROM catalog.product WHERE product_name = $1", data["name"])
    data[price_field] = "125000"
    response = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 303, response.text
    key, product_id = pr25.sql("SELECT product_key, product_id FROM catalog.product WHERE product_name = $1", data["name"])[0]
    try:
        rows = pr25.sql("""
            SELECT variant_id, size_name, variant_sell_price FROM catalog.variant
            JOIN catalog.size ON size_key = variant_size_key WHERE variant_product_key = $1
        """, key)
        assert list(map(tuple, rows)) == [(f"{product_id}-FREESIZE", "Free size", 125_000)]
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", key)
        pr25.sql("DELETE FROM catalog.product WHERE product_key = $1", key)


# UC-14 AC-31: Đổi danh mục khi sửa sản phẩm
def test_uc14_ac31_validates_category_change(pr25):
    product = pr25.product(status="INACTIVE", variants=(("S", None, 0),))
    keys = dict(pr25.sql("""
        SELECT category_name, category_key FROM catalog.category WHERE category_name IN ('Áo bơi', 'Giày đi biển')
    """))
    gender = pr25.sql("SELECT product_gender_key FROM catalog.product WHERE product_key = $1", product.key)[0][0]
    data = {"name": product.name, "gender_key": str(gender), "description": "Mô tả mới"}
    url = f"{PRODUCTS}/{product.key}/edit"
    client = pr25.staff_client()
    rejected = client.post(url, headers=pr25.origin, data={**data, "category_key": str(keys["Giày đi biển"])})
    assert rejected.status_code == 409, rejected.text
    saved = pr25.sql("SELECT product_category_key, product_description FROM catalog.product WHERE product_key = $1", product.key)
    assert tuple(saved[0]) == (product.category_key, product.description)
    accepted = client.post(url, headers=pr25.origin, data={**data, "category_key": str(keys["Áo bơi"])})
    assert accepted.status_code == 303, accepted.text
    saved = pr25.sql("SELECT product_category_key, product_description FROM catalog.product WHERE product_key = $1", product.key)
    assert tuple(saved[0]) == (keys["Áo bơi"], data["description"])
    assert pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_key = $1", product.sizes["S"])


# UC-14 AC-3: Tên sản phẩm trùng bị từ chối và chỉ báo lỗi tại ô tên.
def test_uc14_ac3_displays_duplicate_name_error_at_field(pr25):
    product = pr25.product()
    data = product_form(pr25)
    data["name"] = f"  {product.name.upper()}  "
    response = pr25.staff_client().post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 409
    assert re.search(r'<input name="name"[^>]*aria-invalid="true"[^>]*>', response.text)
    assert response.text.count("Tên sản phẩm đã tồn tại") == 1
    assert pr25.sql("SELECT product_key FROM catalog.product WHERE lower(product_name) = lower($1)", product.name)[0][0] == product.key


@pytest.mark.parametrize("bad_price, error", [
    (None, "Giá bán là bắt buộc"),
    ("0", "Giá bán phải là số nguyên lớn hơn 0"),
    ("abc", "Giá bán phải là số nguyên lớn hơn 0"),
    ("1000000000000", "Giá vượt giới hạn cho phép"),
])
# UC-14 AC-38: Thiếu giá hoặc giá sai của size đã chọn từ chối cả lần lưu và giữ dữ liệu.
def test_uc14_ac38_rejects_missing_or_invalid_selected_price(pr25, bad_price, error):
    sizes = size_keys(pr25)
    data = product_form(pr25)
    fields = {name: f"sell_price_{sizes[name]}" for name in PRICES}
    if bad_price is None:
        data.pop(fields["M"])
    else:
        data[fields["M"]] = bad_price
    response = pr25.staff_client().post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 400
    assert f'value="{data["name"]}"' in response.text
    for name in PRICES:
        assert re.search(rf'name="size_key" value="{sizes[name]}" checked', response.text)
        assert re.search(rf'name="{fields[name]}"[^>]*value="{data.get(fields[name], "")}"', response.text)
    error_id = f"product-price-error-{sizes['M']}"
    assert re.search(rf'name="{fields["M"]}"[^>]*aria-invalid="true" aria-describedby="{error_id}"', response.text)
    assert f'id="{error_id}" role="alert">{error}</small>' in response.text
    if bad_price is None:
        assert "Vui lòng nhập giá bán cho các size đã chọn" in response.text
    assert not pr25.sql("SELECT 1 FROM catalog.product WHERE product_name = $1", data["name"])
    assert not pr25.sql("""
        SELECT 1 FROM catalog.variant JOIN catalog.product ON product_key = variant_product_key
        WHERE product_name = $1
    """, data["name"])


# UC-14 AC-38: Lưu đúng giá các size được chọn và bỏ qua cả giá sai của size không chọn.
def test_uc14_ac38_ignores_price_for_unselected_size(pr25):
    data = product_form(pr25)
    data[f"sell_price_{size_keys(pr25)['L']}"] = "abc"
    response = pr25.staff_client().post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 303, response.text
    key = pr25.sql("SELECT product_key FROM catalog.product WHERE product_name = $1", data["name"])[0][0]
    try:
        rows = pr25.sql("""
            SELECT size_name, variant_sell_price FROM catalog.variant
            JOIN catalog.size ON size_key = variant_size_key WHERE variant_product_key = $1
        """, key)
        assert dict(rows) == PRICES
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", key)
        pr25.sql("DELETE FROM catalog.product WHERE product_key = $1", key)


# UC-14 AC-19: Lọc và mở chi tiết từ danh sách trong cùng trang.
def test_uc14_ac19_keeps_filtered_selection(pr25):
    product = pr25.product(status="INACTIVE")
    client = pr25.staff_client()
    query = {"q": product.id, "category_key": str(product.category_key), "status": "INACTIVE"}
    page = client.get(PRODUCTS, params=query)
    assert page.status_code == 200
    assert 'aria-current="true"' in page.text
    assert f'<h2>{product.name}</h2>' in page.text
    assert 'Xem cửa hàng' not in page.text
    assert f'category_key={product.category_key}' in page.text
    detail = client.get(f"{PRODUCTS}/{product.key}/edit", params={**query, "tab": "gallery"},
                        headers={"HX-Request": "true"})
    assert detail.status_code == 200
    assert 'aria-current="page">Bộ ảnh' in detail.text
    assert 'no-store' in detail.headers["cache-control"]
    empty = client.get(PRODUCTS, params={**query, "status": "ACTIVE"})
    assert 'Không có sản phẩm phù hợp' in empty.text
    assert 'id="editor"' not in empty.text
    assert client.get(f"{PRODUCTS}/{uuid4()}/edit").status_code == 404
