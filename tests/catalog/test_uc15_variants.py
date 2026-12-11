import re
from unittest.mock import AsyncMock

import pytest

from app.modules.catalog import cache
from app.modules.inventory import facade as inventory


PRODUCTS = "/api/v1/catalog/staff/products"


def size_keys(pr25):
    return {name: str(key) for name, key in pr25.sql("SELECT size_name, size_key FROM catalog.size")}


def variant_prices(pr25, product_key):
    return dict(pr25.sql("""
        SELECT size_name, variant_sell_price FROM catalog.variant
        JOIN catalog.size ON size_key = variant_size_key WHERE variant_product_key = $1
    """, product_key))


# UC-15 AC-2: Sinh mã SKU tự nhiên chuẩn hóa
def test_uc15_ac2_sku_keeps_only_letters_and_digits(pr25):
    category = pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Kính bơi'")[0][0]
    product = pr25.product(status="INACTIVE", category_key=category)
    key = pr25.sql("SELECT size_key FROM catalog.size WHERE size_name = 'Free size'")[0][0]
    try:
        response = pr25.staff_client().post(
            f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
            data={"size_key": str(key), f"sell_price_{key}": "125000"},
        )
        assert response.status_code == 303, response.text
        rows = pr25.sql(
            "SELECT variant_id, variant_sell_price FROM catalog.variant WHERE variant_product_key = $1", product.key,
        )
        assert [tuple(row) for row in rows] == [(f"{product.id}-FREESIZE", 125_000)]
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", product.key)


# UC-15 AC-26: Chỉ thêm biến thể đúng loại size
def test_uc15_ac26_rejects_batch_with_out_of_type_size(pr25):
    product = pr25.product(status="INACTIVE")
    client = pr25.staff_client()
    url = f"{PRODUCTS}/{product.key}"
    sizes = dict(pr25.sql("SELECT size_name, size_key FROM catalog.size WHERE size_name IN ('S', '36')"))
    page = client.get(f"{url}/edit")
    assert page.status_code == 200
    assert f'name="size_key" value="{sizes["S"]}"' in page.text
    assert f'name="size_key" value="{sizes["36"]}"' not in page.text
    assert f'name="sell_price_{sizes["S"]}"' in page.text
    assert f'name="sell_price_{sizes["36"]}"' not in page.text
    response = client.post(f"{url}/variants", headers=pr25.origin, data={
        "size_key": [str(sizes["S"]), str(sizes["36"])],
    })
    assert response.status_code == 400
    assert "Size đã chọn không thuộc loại size của danh mục" in response.text
    assert not pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_product_key = $1", product.key)


# UC-15 AC-7: Chưa chọn size mới và chưa đổi giá
def test_uc15_ac7_requires_selection_or_price_change(pr25, monkeypatch):
    product = pr25.product(variants=(("M", 320_000, 2),))
    invalidate = AsyncMock()
    monkeypatch.setattr(cache, "invalidate", invalidate)
    response = pr25.staff_client().post(
        f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
        data={f"sell_price_{size_keys(pr25)['M']}": "320000"},
    )
    assert response.status_code == 400
    assert "Vui lòng chọn ít nhất một size hoặc sửa giá" in response.text
    assert variant_prices(pr25, product.key) == {"M": 320_000}
    invalidate.assert_not_awaited()


# UC-15 AC-19: Thêm size cho sản phẩm Đang bán
def test_uc15_ac19_adds_priced_size_to_active_product(pr25, monkeypatch):
    product = pr25.product(status="ACTIVE", variants=(("M", 320_000, 2),))
    sizes = size_keys(pr25)
    invalidate = AsyncMock()
    monkeypatch.setattr(cache, "invalidate", invalidate)
    client = pr25.staff_client()
    try:
        response = client.post(f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin, data={
            "size_key": [sizes["M"], sizes["XL"]], f"sell_price_{sizes['XL']}": "340000",
        })
        assert response.status_code == 303, response.text
        assert "Đã tạo 1 biến thể mới, bỏ qua 1 size đã có biến thể" in client.get(response.headers["location"]).text
        assert variant_prices(pr25, product.key) == {"M": 320_000, "XL": 340_000}
        assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "ACTIVE"
        invalidate.assert_awaited_once_with(cache.PRODUCTS)
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1 AND variant_id = $2",
                 product.key, f"{product.id}-XL")


@pytest.mark.parametrize(("price", "error"), [
    (None, "Giá bán là bắt buộc"),
    ("0", "Giá bán phải là số nguyên lớn hơn 0"),
    ("abc", "Giá bán phải là số nguyên lớn hơn 0"),
    ("1000000000000", "Giá vượt giới hạn cho phép"),
])
# UC-15 AC-27: Tạo biến thể bắt buộc giá theo size
def test_uc15_ac27_validates_prices_for_new_selected_sizes(pr25, monkeypatch, price, error):
    product = pr25.product(status="INACTIVE")
    xl, two_xl = (size_keys(pr25)[name] for name in ("XL", "2XL"))
    invalidate = AsyncMock()
    monkeypatch.setattr(cache, "invalidate", invalidate)
    client = pr25.staff_client()
    path = f"{PRODUCTS}/{product.key}/variants"
    data = {"size_key": [xl, two_xl], f"sell_price_{xl}": "340000"}
    if price is not None:
        data[f"sell_price_{two_xl}"] = price
    failed = client.post(path, headers=pr25.origin, data=data)
    assert failed.status_code == 400
    assert not variant_prices(pr25, product.key)
    assert f'name="size_key" value="{two_xl}" checked' in failed.text
    assert f'id="variant-price-error-{two_xl}" role="alert">{error}' in failed.text
    assert f'id="variant-price-error-{xl}"' not in failed.text
    assert f'name="sell_price_{xl}" data-size-price inputmode="numeric" placeholder="Giá bán" value="340000"' in failed.text
    invalidate.assert_not_awaited()

    try:
        saved = client.post(path, headers=pr25.origin, data={
            "size_key": xl, f"sell_price_{xl}": "340000", f"sell_price_{two_xl}": "abc",
        })
        assert saved.status_code == 303, saved.text
        assert variant_prices(pr25, product.key) == {"XL": 340_000}
        invalidate.assert_awaited_once_with(cache.PRODUCTS)
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", product.key)


# UC-15 AC-28: Ghi đè giá size đã có từ khung biến thể
def test_uc15_ac28_updates_existing_prices_and_creates_new_sizes(pr25, monkeypatch):
    product = pr25.product(status="INACTIVE", variants=(("S", 300_000, 2), ("M", 300_000, 2)))
    sizes = size_keys(pr25)
    m, xl, two_xl = sizes["M"], sizes["XL"], sizes["2XL"]
    invalidate = AsyncMock()
    monkeypatch.setattr(cache, "invalidate", invalidate)
    staff = pr25.staff_client()
    path = f"{PRODUCTS}/{product.key}"
    page = staff.get(path + "/edit")
    assert f'name="size_key" value="{m}" checked disabled>M <small' in page.text
    assert "Đã có</small>" in page.text
    assert f'id="variant-price-{m}" name="sell_price_{m}"' in page.text
    assert 'value="300000" required' in page.text
    assert 'id="size-prices"' not in page.text
    try:
        saved = staff.post(path + "/variants", headers=pr25.origin, data={
            "size_key": xl, f"sell_price_{m}": "350000", f"sell_price_{xl}": "340000",
        })
        assert saved.status_code == 303, saved.text
        assert "Đã tạo 1 biến thể mới, đã cập nhật giá 1 size" in staff.get(saved.headers["location"]).text
        assert variant_prices(pr25, product.key) == {"S": 300_000, "M": 350_000, "XL": 340_000}
        invalidate.assert_awaited_once_with(cache.PRODUCTS)
        invalidate.reset_mock()

        saved = staff.post(path + "/variants", headers=pr25.origin, data={f"sell_price_{m}": "360000"})
        assert saved.status_code == 303, saved.text
        assert "Đã cập nhật giá 1 size" in staff.get(saved.headers["location"]).text
        expected = {"S": 300_000, "M": 360_000, "XL": 340_000}
        assert variant_prices(pr25, product.key) == expected
        invalidate.assert_awaited_once_with(cache.PRODUCTS)
        invalidate.reset_mock()

        failed = staff.post(path + "/variants", headers=pr25.origin, data={
            "size_key": two_xl, f"sell_price_{m}": "", f"sell_price_{two_xl}": "370000",
        })
        assert failed.status_code == 400
        assert f'id="variant-price-error-{m}" role="alert">Giá bán không được để trống' in failed.text
        assert variant_prices(pr25, product.key) == expected
        invalidate.assert_not_awaited()

        monkeypatch.setattr(inventory, "has_confirmed_receipt", AsyncMock(return_value=True))
        locked = staff.get(path + "/edit")
        assert f'name="size_key" value="{two_xl}" disabled' in locked.text
        assert re.search(fr'<input id="variant-price-{two_xl}"[^>]* disabled', locked.text)
        assert not re.search(fr'<input id="variant-price-{m}"[^>]* disabled', locked.text)
        assert "<button>Lưu biến thể</button>" in locked.text
        saved = staff.post(path + "/variants", headers=pr25.origin, data={f"sell_price_{m}": "375000"})
        assert saved.status_code == 303, saved.text
        expected["M"] = 375_000
        assert variant_prices(pr25, product.key) == expected
        invalidate.assert_awaited_once_with(cache.PRODUCTS)
        invalidate.reset_mock()

        failed = staff.post(path + "/variants", headers=pr25.origin, data={
            "size_key": two_xl, f"sell_price_{two_xl}": "370000", f"sell_price_{m}": "400000",
        })
        assert failed.status_code == 409
        assert "Sản phẩm đã nhập kho" in failed.text
        assert variant_prices(pr25, product.key) == expected
        invalidate.assert_not_awaited()
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1 AND variant_id IN ($2, $3)",
                 product.key, f"{product.id}-XL", f"{product.id}-2XL")
