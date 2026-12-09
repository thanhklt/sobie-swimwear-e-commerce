from unittest.mock import AsyncMock
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from app.modules.catalog import cache
from app.modules.catalog.repository import CatalogRepository


PRODUCTS = "/api/v1/catalog/staff/products"


def product_form(pr25):
    gender = pr25.sql("SELECT gender_key FROM catalog.gender WHERE gender_name = 'Nữ'")[0][0]
    sizes = pr25.sql("SELECT size_key FROM catalog.size WHERE size_name IN ('S', 'M')")
    return {"name": f"Áo bơi {uuid4().hex}", "gender_key": str(gender), "size_key": [str(row[0]) for row in sizes]}


# UC-14 AC-21: Tạo sản phẩm với 1 giới tính, nhiều size, chưa thuộc danh mục/bộ sưu tập
def test_uc14_ac21_creates_initial_variants(pr25):
    data = product_form(pr25)
    client = pr25.staff_client()
    page = client.get(f"{PRODUCTS}/new")
    assert page.status_code == 200
    assert 'name="category_key"' not in page.text and 'name="collection_key"' not in page.text
    blank = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data={**data, "size_key": []})
    assert blank.status_code == 400 and "Vui lòng chọn ít nhất một size" in blank.text
    response = client.post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 303, response.text
    key, product_id, status = pr25.sql("""
        SELECT product_key, product_id, product_status FROM catalog.product WHERE product_name = $1
    """, data["name"])[0]
    try:
        assert status == "INACTIVE"
        rows = pr25.sql("""
            SELECT variant_id, variant_sell_price, variant_quantity, variant_cost_price
            FROM catalog.variant WHERE variant_product_key = $1 ORDER BY variant_id
        """, key)
        assert [tuple(row) for row in rows] == [
            (f"{product_id}-M", None, 0, 0), (f"{product_id}-S", None, 0, 0),
        ]
        assert not pr25.sql("SELECT 1 FROM catalog.product_category WHERE product_category_product_key = $1", key)
        assert not pr25.sql("SELECT 1 FROM catalog.product_collection WHERE product_collection_product_key = $1", key)
        assert client.get(response.headers["location"]).status_code == 200
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", key)
        pr25.sql("DELETE FROM catalog.product WHERE product_key = $1", key)


# UC-14 AC-32: Tạo sản phẩm và biến thể nguyên tử
def test_uc14_ac32_rolls_back_product_and_variants(pr25, monkeypatch):
    inserted = []

    async def fail_second_variant(self, db, variants):
        db.add(variants[0])
        await db.flush()
        inserted.append(variants[0].variant_key)
        raise SQLAlchemyError("variant insert failed")

    invalidate = AsyncMock()
    monkeypatch.setattr(CatalogRepository, "insert_variants", fail_second_variant)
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
