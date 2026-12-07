from unittest.mock import AsyncMock
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError

from app.config.settings import Config
from app.modules.catalog import cache
from app.modules.catalog.repository import CatalogRepository


PRODUCTS = "/api/v1/catalog/staff/products"


def product_form(pr25):
    gender = pr25.sql("SELECT gender_key FROM catalog.gender WHERE gender_name = 'Nữ'")[0][0]
    sizes = pr25.sql("SELECT size_key FROM catalog.size WHERE size_name IN ('S', 'M')")
    return {"name": f"Áo bơi {uuid4().hex}", "gender_key": str(gender), "size_key": [str(row[0]) for row in sizes]}


# UC-14 AC-21: Tạo sản phẩm với 1 giới tính, nhiều size, chưa thuộc danh mục/bộ sưu tập
def test_uc14_ac21_creates_initial_variants(pr25, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    data = product_form(pr25)
    client = pr25.client()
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
            SELECT variant_id, variant_sell_price, variant_status, variant_quantity, variant_cost_price
            FROM catalog.variant WHERE variant_product_key = $1 ORDER BY variant_id
        """, key)
        assert [tuple(row) for row in rows] == [
            (f"{product_id}-M", None, "ACTIVE", 0, 0), (f"{product_id}-S", None, "ACTIVE", 0, 0),
        ]
        assert not pr25.sql("SELECT 1 FROM catalog.product_category WHERE product_category_product_key = $1", key)
        assert not pr25.sql("SELECT 1 FROM catalog.product_collection WHERE product_collection_product_key = $1", key)
        assert client.get(response.headers["location"]).status_code == 200
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", key)
        pr25.sql("DELETE FROM catalog.product WHERE product_key = $1", key)


# UC-14 AC-32: Tạo sản phẩm và biến thể nguyên tử
def test_uc14_ac32_rolls_back_product_and_variants(pr25, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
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
    response = pr25.client().post(f"{PRODUCTS}/new", headers=pr25.origin, data=data)
    assert response.status_code == 503 and "vui lòng thử lại" in response.text
    assert len(inserted) == 1
    assert not pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_key = $1", inserted[0])
    assert not pr25.sql("SELECT 1 FROM catalog.product WHERE product_name = $1", data["name"])
    invalidate.assert_not_awaited()
