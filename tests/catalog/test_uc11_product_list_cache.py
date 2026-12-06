from contextlib import asynccontextmanager
from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import RedisError
from sqlmodel import select

from app.config.settings import Config
from app.main import app
from app.modules.catalog import cache, models, service as catalog_service
from app.modules.catalog.service import CatalogService
from app.modules.reporting import facade as reporting
from app.modules.reporting.schemas import TopSeller


SEARCH = "/api/v1/catalog/search"
STAFF = "/api/v1/catalog/staff"
HTML = {"Accept": "text/html"}


class CatalogRedis:
    def __init__(self):
        self.data = {}
        self.ttls = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, *, ex):
        self.data[key] = value
        self.ttls[key] = ex

    async def delete(self, *keys):
        for key in keys:
            self.data.pop(key, None)
            self.ttls.pop(key, None)


@pytest.fixture
def redis(monkeypatch):
    fake = CatalogRedis()
    monkeypatch.setattr(cache, "get_redis", lambda: fake)
    return fake


# UC-11 AC-14: Tìm kiếm từ danh sách Redis và giữ HTTP header
@pytest.mark.parametrize("hx", [False, True])
def test_uc11_ac14_search_reads_product_list_from_cache(redis, monkeypatch, hx):
    @asynccontextmanager
    async def session():
        yield None

    category = cache.Taxon(key=uuid4(), name="Bikini")
    gender = cache.Taxon(key=uuid4(), name="Nữ")
    size = cache.Taxon(key=uuid4(), name="M")
    product = cache.Product(
        product_key=uuid4(), product_id="SP-0100", product_name="Bikini hoa nhí", product_description=None,
        product_created_at=datetime.now(UTC), image=None, category=category, gender=gender, collections=[],
        size_keys={size.key}, sellable_size_keys={size.key}, min_price=300_000, max_price=300_000,
        discount_percent=None, out_of_stock=False,
        variants=[cache.CardVariant(variant_key=uuid4(), size_name=size.name, in_stock=True)],
    )
    redis.data[cache.PRODUCTS] = cache.PRODUCT_LIST.dump_json([product])
    redis.data[cache.TAXA] = cache.TAXONOMIES.dump_json(cache.Taxa(
        categories=[category], genders=[gender], sizes=[size], collections=[], navigation=(),
    ))
    monkeypatch.setitem(app.state._state, "catalog", CatalogService(session, repository=object()))
    headers = HTML | ({"HX-Request": "true"} if hx else {})
    with TestClient(app, base_url="https://testserver") as client:
        response = client.get(SEARCH, params={"q": "bikini"}, headers=headers)
    assert response.status_code == 200
    assert product.product_name in response.text
    assert response.headers["Cache-Control"] == "private, no-cache"
    assert "ETag" not in response.headers


# UC-11 AC-27: Nhân viên thay đổi sản phẩm làm mới danh sách cache
def test_uc11_ac27_staff_change_deletes_cache(pr25, redis, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    # Mô phỏng kiểm tra phiếu nhập chưa triển khai: sản phẩm chưa có phiếu CONFIRMED.
    monkeypatch.setattr(CatalogService, "_require_editable", AsyncMock())
    product = pr25.product(variants=(("M", 300_000, 1, "ACTIVE"),))
    category, gender = pr25.sql("""
        SELECT product_category_key, product_gender_key FROM catalog.product WHERE product_key = $1
    """, product.key)[0]
    client = pr25.client()
    before = client.get(SEARCH, params={"q": product.name}, headers=HTML)
    assert before.status_code == 200 and product.name in before.text
    assert redis.ttls[cache.PRODUCTS] == 3600

    new_name = f"Tên mới {uuid4().hex}"
    written = client.post(f"{STAFF}/products/{product.key}/edit", headers=pr25.origin, data={
        "name": new_name, "description": product.description, "category_key": str(category), "gender_key": str(gender),
    })
    assert written.status_code == 303
    assert cache.PRODUCTS not in redis.data
    after = client.get(SEARCH, params={"q": new_name}, headers=HTML)
    assert after.status_code == 200 and new_name in after.text
    assert redis.ttls[cache.PRODUCTS] == 3600
    cached = cache.PRODUCT_LIST.validate_json(redis.data[cache.PRODUCTS])
    assert next(row for row in cached if row.product_key == product.key).product_name == new_name


# UC-11 AC-28: Tìm kiếm dùng DB khi Redis lỗi
@pytest.mark.parametrize("operation", ["get", "set"])
def test_uc11_ac28_redis_down_falls_back_to_db(pr25, redis, monkeypatch, caplog, operation):
    monkeypatch.setattr(redis, operation, AsyncMock(side_effect=RedisError("offline")))
    product = pr25.product(variants=(("M", 300_000, 1, "ACTIVE"),))
    response = pr25.client().get(SEARCH, params={"q": product.name}, headers=HTML)
    assert response.status_code == 200
    assert product.name in response.text
    assert f"Redis {operation.upper()} catalog:products failed" in caplog.text


# UC-14 AC-26: Xử lý lỗi xóa key Redis sau khi commit DB thành công
def test_uc14_ac26_delete_failure_preserves_committed_status(pr25, redis, monkeypatch, caplog):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    # Mô phỏng sản phẩm chưa có phiếu CONFIRMED trong phần kiểm tra chưa triển khai.
    monkeypatch.setattr(CatalogService, "_require_editable", AsyncMock())
    product = pr25.product(variants=(("M", 300_000, 1, "ACTIVE"),))
    monkeypatch.setattr(reporting, "get_top_sellers", AsyncMock(
        return_value=[TopSeller(product_id=product.id, quantity=10)],
    ))
    client = pr25.client()
    assert product.name in client.get(SEARCH, params={"q": product.name}, headers=HTML).text
    original = redis.data[cache.PRODUCTS]
    delete = AsyncMock(side_effect=RedisError("offline"))
    monkeypatch.setattr(redis, "delete", delete)
    response = client.post(f"{STAFF}/products/{product.key}/status", headers=pr25.origin, data={"status": "INACTIVE"})
    assert response.status_code == 303
    assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "INACTIVE"
    delete.assert_awaited_once_with(cache.PRODUCTS, cache.TAXA)
    assert "Redis DEL catalog:products, catalog:taxa failed" in caplog.text
    assert redis.data[cache.PRODUCTS] == original
    assert product.name in client.get(SEARCH, params={"q": product.name}, headers=HTML).text
    assert client.get(product.url, headers=HTML).status_code == 404
    assert not client.get("/", headers=HTML).context["home"].best_sellers
    redis.data.pop(cache.PRODUCTS)
    refreshed = client.get(SEARCH, params={"q": product.name}, headers=HTML)
    assert refreshed.status_code == 200 and not refreshed.context["items"]


# UC-17 AC-20: Xóa cache storefront sau commit cập nhật phân loại
def test_uc17_ac20_taxonomy_change_deletes_cache_after_commit(pr25, redis, monkeypatch, tmp_path):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(catalog_service, "_BANNER_DIR", tmp_path)
    redis.data.update({cache.PRODUCTS: b"[]", cache.TAXA: b"{}"})
    name = f"Bộ sưu tập {uuid4().hex}"
    original_delete = redis.delete

    async def delete_after_commit(*keys):
        async with pr25.sessions() as db:
            key = (await db.exec(select(models.Collection.collection_key).where(
                models.Collection.collection_name == name,
            ))).one()
        assert key
        await original_delete(*keys)

    monkeypatch.setattr(redis, "delete", delete_after_commit)
    try:
        response = pr25.client().post(
            f"{STAFF}/taxonomy/collections", headers=pr25.origin, data={"name": name},
            files={"banner_image": ("banner.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        )
        assert response.status_code == 303
        assert not redis.data
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_name = $1", name)


# UC-17 AC-24: Xử lý lỗi Redis sau khi cơ sở dữ liệu đã commit thành công
def test_uc17_ac24_redis_delete_failure_preserves_taxonomy(pr25, redis, monkeypatch, caplog):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    delete = AsyncMock(side_effect=RedisError("offline"))
    monkeypatch.setattr(redis, "delete", delete)
    name = f"Kính bơi {uuid4().hex}"
    try:
        response = pr25.client().post(f"{STAFF}/taxonomy/categories", headers=pr25.origin, data={"name": name})
        assert response.status_code == 303
        assert pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = $1", name)
        delete.assert_awaited_once_with(cache.TAXA, cache.PRODUCTS)
        assert "Redis DEL catalog:taxa, catalog:products failed" in caplog.text
    finally:
        pr25.sql("DELETE FROM catalog.category WHERE category_name = $1", name)
