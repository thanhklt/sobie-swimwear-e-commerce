import asyncio
import re
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from sqlmodel import select

from app.config.settings import Config
from app.main import app
from app.modules.catalog import cache, models


TAXONOMY = "/api/v1/catalog/staff/taxonomy"
CATEGORIES = f"{TAXONOMY}/categories"
COLLECTIONS = f"{TAXONOMY}/collections"


@pytest.fixture
def taxonomy(pr25, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    client = pr25.client()
    suffix = uuid4().hex

    with ExitStack() as cleanup:
        def create(name, collection=False, *, home_order=None):
            if collection:
                key = pr25.sql("""
                    INSERT INTO catalog.collection (
                        collection_name, collection_banner_image_url, collection_home_order_no
                    ) VALUES ($1, '/static/images/collections/he-2026.jpg', $2) RETURNING collection_key
                """, name, home_order)[0][0]
                cleanup.callback(pr25.sql, "DELETE FROM catalog.collection WHERE collection_key = $1", key)
                cleanup.callback(pr25.sql, """
                    DELETE FROM catalog.product_collection WHERE product_collection_collection_key = $1
                """, key)
            else:
                key = pr25.sql("""
                    INSERT INTO catalog.category (category_name) VALUES ($1) RETURNING category_key
                """, name)[0][0]
                cleanup.callback(pr25.sql, "DELETE FROM catalog.category WHERE category_key = $1", key)
                cleanup.callback(pr25.sql, """
                    DELETE FROM catalog.product_category WHERE product_category_category_key = $1
                """, key)
            return key

        def post(path, **data):
            return client.post(path, headers=pr25.origin, data=data)

        def add(key, *products, collection=False):
            index = COLLECTIONS if collection else CATEGORIES
            return post(f"{index}/{key}/products", product_key=[str(product.key) for product in products])

        def remove(key, *products, collection=False):
            index = COLLECTIONS if collection else CATEGORIES
            return post(f"{index}/{key}/products/remove", product_key=[str(product.key) for product in products], confirm="yes")

        yield SimpleNamespace(create=create, post=post, add=add, remove=remove, client=client, suffix=suffix)


def category_members(pr25, key):
    return {row[0] for row in pr25.sql("""
        SELECT product_category_product_key FROM catalog.product_category WHERE product_category_category_key = $1
    """, key)}


def collection_members(pr25, key):
    return {row[0] for row in pr25.sql("""
        SELECT product_collection_product_key FROM catalog.product_collection WHERE product_collection_collection_key = $1
    """, key)}


@pytest.fixture
def received_product(pr25, catalog_product, taxonomy):
    product = catalog_product(f"Bikini {taxonomy.suffix}", f"Bikini {taxonomy.suffix}", "Nữ", size="M")
    key = pr25.sql("""
        INSERT INTO inventory.goods_receipt_detail (
            goods_receipt_detail_goods_receipt_key, goods_receipt_detail_variant_key,
            goods_receipt_detail_quantity, goods_receipt_detail_unit_price, goods_receipt_detail_total_price
        )
        SELECT goods_receipt_key, $1, 1, 100000, 100000
        FROM inventory.goods_receipt WHERE goods_receipt_status = 'CONFIRMED' LIMIT 1
        RETURNING goods_receipt_detail_key
    """, product.sizes["M"])[0][0]
    try:
        yield product, key
    finally:
        pr25.sql("DELETE FROM inventory.goods_receipt_detail WHERE goods_receipt_detail_key = $1", key)


# UC-17 AC-4: Chặn tên để trống
def test_uc17_ac4_rejects_blank_name(monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    save = AsyncMock()
    load = AsyncMock(return_value={"kind": "categories", "q": "", "items": []})
    monkeypatch.setitem(app.state._state, "catalog", SimpleNamespace(create_taxonomy=save, get_taxonomy_page=load))
    with TestClient(app, base_url="https://testserver") as client:
        for value in ("", "   "):
            response = client.post(CATEGORIES, data={"name": value}, headers={"Origin": "https://testserver"})
            assert response.status_code == 400
            assert "Tên không được để trống" in response.text
        assert client.get(f"{TAXONOMY}/genders").status_code == 404
        assert client.get(f"{TAXONOMY}/sizes").status_code == 404
    save.assert_not_awaited()


# UC-17 AC-9: Sửa tên danh mục thành công
def test_uc17_ac9_renames_category_with_received_product(pr25, taxonomy, received_product):
    product, _ = received_product
    others = [pr25.product() for _ in range(2)]
    assert taxonomy.add(product.category_key, *others).status_code == 303
    try:
        name = f"Đồ bơi hai mảnh {taxonomy.suffix}"
        response = taxonomy.post(f"{CATEGORIES}/{product.category_key}/edit", name=name)
        assert response.status_code == 303
        assert name in taxonomy.client.get(response.headers["location"]).text
        assert category_members(pr25, product.category_key) == {product.key, *(item.key for item in others)}
        assert name in taxonomy.client.get(product.url).text
    finally:
        pr25.sql("""
            DELETE FROM catalog.product_category
            WHERE product_category_category_key = $1 AND product_category_product_key = ANY($2::uuid[])
        """, product.category_key, [item.key for item in others])


# UC-17 AC-10: Chặn sửa tên trùng với mục khác cùng loại
def test_uc17_ac10_rejects_duplicate_name(pr25, taxonomy):
    taxonomy.create(f"Bikini {taxonomy.suffix}")
    original = f"Phụ kiện {taxonomy.suffix}"
    key = taxonomy.create(original)
    response = taxonomy.post(f"{CATEGORIES}/{key}/edit", name=f" bikini   {taxonomy.suffix.upper()} ")
    assert response.status_code == 409 and "Tên đã tồn tại" in response.text
    assert pr25.sql("SELECT category_name FROM catalog.category WHERE category_key = $1", key)[0][0] == original


# UC-17 AC-12: Chặn xóa danh mục đang có sản phẩm
def test_uc17_ac12_restricts_delete_with_products(pr25, taxonomy):
    key = taxonomy.create(f"Bikini {taxonomy.suffix}")
    products = [pr25.product() for _ in range(3)]
    assert taxonomy.add(key, *products).status_code == 303
    response = taxonomy.post(f"{CATEGORIES}/{key}/delete", confirm="yes")
    assert response.status_code == 409
    assert "Đang có 3 sản phẩm thuộc danh mục này, không thể xóa" in response.text
    assert category_members(pr25, key) == {product.key for product in products}


# UC-17 AC-23: Chặn xóa khi có liên kết phát sinh đồng thời
def test_uc17_ac23_concurrent_membership_restricts_delete(pr25, taxonomy, monkeypatch):
    from app.modules.catalog.repository import CatalogRepository

    key = taxonomy.create(f"Phụ kiện {taxonomy.suffix}")
    product = pr25.product()

    async def exercise():
        started = asyncio.Event()
        lock_item = CatalogRepository.find_taxonomy_item

        async def signal_lock(repo, db, kind, item_key, **kwargs):
            started.set()
            return await lock_item(repo, db, kind, item_key, **kwargs)

        monkeypatch.setattr(CatalogRepository, "find_taxonomy_item", signal_lock)
        service = app.state.catalog
        from app.modules.catalog.schemas import CatalogError, ConfirmForm

        async with pr25.sessions() as db:
            async with db.begin():
                db.add(models.ProductCategory(
                    product_category_product_key=product.key, product_category_category_key=key,
                ))
                await db.flush()
                task = asyncio.create_task(service.delete_taxonomy("categories", key, ConfirmForm(confirm="yes")))
                await asyncio.wait_for(started.wait(), timeout=5)
            with pytest.raises(CatalogError, match="Đang có 1 sản phẩm thuộc danh mục này"):
                await asyncio.wait_for(task, timeout=5)

    asyncio.run(exercise())
    assert category_members(pr25, key) == {product.key}


# UC-17 AC-35: Tìm danh mục theo tên
def test_uc17_ac35_searches_category_names(taxonomy):
    keyword = f"Swim {taxonomy.suffix}"
    names = [f"{keyword} Nam", f"{keyword} Nữ", f"Wetsuit {taxonomy.suffix}"]
    for name in names:
        taxonomy.create(name)
    response = taxonomy.client.get(CATEGORIES, params={"q": f"   swim   {taxonomy.suffix}  "})
    assert response.status_code == 200
    assert all(name in response.text for name in names[:2]) and names[2] not in response.text
    empty = taxonomy.client.get(CATEGORIES, params={"q": f"Kính lặn {taxonomy.suffix}"})
    assert "Không tìm thấy mục phù hợp" in empty.text and "Bỏ lọc" in empty.text


# UC-17 AC-36: Tìm bộ sưu tập theo tên
def test_uc17_ac36_search_keeps_home_collections(empty_home_collection_slots, taxonomy):
    hot = f"So Hot {taxonomy.suffix}"
    seaside = f"Seaside Holidays {taxonomy.suffix}"
    taxonomy.create(hot, collection=True, home_order=1)
    taxonomy.create(seaside, collection=True, home_order=2)
    taxonomy.create(f"Hè 2026 {taxonomy.suffix}", collection=True)
    page = taxonomy.client.get(COLLECTIONS, params={"q": f"hot {taxonomy.suffix}"})
    assert page.status_code == 200
    home, table = page.text.split("<table>", 1)
    assert hot in home and seaside in home
    assert hot in table and seaside not in table


# UC-17 AC-37: Thêm nhiều sản phẩm vào danh mục, sản phẩm giữ danh mục cũ
def test_uc17_ac37_adds_many_and_keeps_old_category(pr25, taxonomy, catalog_product, monkeypatch):
    old_name = f"Phụ kiện {taxonomy.suffix}"
    products = [catalog_product(f"Kính {i} {taxonomy.suffix}", old_name, "Nữ") for i in (1, 2)]
    key = taxonomy.create(f"Kính bơi {taxonomy.suffix}")
    expected = {product.key for product in products}

    candidates = taxonomy.client.get(f"{CATEGORIES}/{key}/candidates", params={
        "q": products[0].id, "category_key": str(products[0].category_key),
    }, headers={"HX-Request": "true"})
    assert candidates.status_code == 200 and "<html" not in candidates.text
    assert products[0].id in candidates.text and old_name in candidates.text
    assert products[1].id not in candidates.text

    async def verify_after_commit(*keys):
        assert keys == (cache.TAXA, cache.PRODUCTS)
        async with pr25.sessions() as db:
            membership = models.ProductCategory
            rows = await db.exec(select(membership.product_category_product_key).where(
                membership.product_category_category_key == key,
            ))
            assert set(rows) == expected

    delete = AsyncMock(side_effect=verify_after_commit)
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    response = taxonomy.add(key, *products)
    assert response.status_code == 303 and "added=2" in response.headers["location"]
    assert category_members(pr25, key) == category_members(pr25, products[0].category_key) == expected
    delete.assert_awaited_once()


# UC-17 AC-38: Thêm và gỡ sản phẩm đã nhập kho
def test_uc17_ac38_membership_changes_keep_confirmed_receipt(pr25, taxonomy, received_product):
    product, line_key = received_product
    key = taxonomy.create(f"So Hot {taxonomy.suffix}", collection=True)
    snapshot = """
        SELECT line.*, variant.* FROM inventory.goods_receipt_detail AS line
        JOIN catalog.variant AS variant ON variant_key = goods_receipt_detail_variant_key
        WHERE goods_receipt_detail_key = $1
    """
    before = pr25.sql(snapshot, line_key)
    assert taxonomy.add(key, product, collection=True).status_code == 303
    assert taxonomy.remove(product.category_key, product).status_code == 303
    assert collection_members(pr25, key) == {product.key}
    assert not category_members(pr25, product.category_key)
    assert pr25.sql(snapshot, line_key) == before


# UC-17 AC-39: Gỡ sản phẩm khỏi danh mục cuối cùng
def test_uc17_ac39_removes_last_category_keep_storefront_search(pr25, taxonomy, catalog_product):
    category = f"Phụ kiện {taxonomy.suffix}"
    name = f"Kính {taxonomy.suffix}"
    product = catalog_product(name, category, "Nữ")
    assert taxonomy.remove(product.category_key, product).status_code == 303
    assert not category_members(pr25, product.category_key)
    path = "/api/v1/catalog/search"
    assert name in taxonomy.client.get(path, params={"q": name}).text
    assert name not in taxonomy.client.get(path, params={"category": category}).text
    assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "ACTIVE"


# UC-17 AC-40: Gỡ nhiều sản phẩm khỏi bộ sưu tập
def test_uc17_ac40_removes_selected_collection_links(pr25, taxonomy, catalog_product):
    names = [f"So Hot {taxonomy.suffix}", f"LANE {taxonomy.suffix}"]
    category = f"Bikini {taxonomy.suffix}"
    products = [catalog_product(f"Áo bơi {i} {taxonomy.suffix}", category, "Nữ", collections=names) for i in range(4)]
    first, second = [
        pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_name = $1", name)[0][0]
        for name in names
    ]
    response = taxonomy.remove(first, *products[:2], collection=True)
    assert response.status_code == 303 and "removed=2" in response.headers["location"]
    assert collection_members(pr25, first) == {product.key for product in products[2:]}
    expected = {product.key for product in products}
    assert collection_members(pr25, second) == category_members(pr25, products[0].category_key) == expected


# UC-17 AC-41: Thêm sản phẩm đã có trong mục
def test_uc17_ac41_skips_existing_links(pr25, taxonomy):
    key = taxonomy.create(f"Bikini {taxonomy.suffix}")
    first, second = pr25.product(), pr25.product(status="INACTIVE")
    assert taxonomy.add(key, first).status_code == 303
    response = taxonomy.add(key, first, second)
    assert response.status_code == 303 and "added=1" in response.headers["location"]
    assert category_members(pr25, key) == {first.key, second.key}


# UC-17 AC-42: Thêm sản phẩm vào mục vừa bị xóa
def test_uc17_ac42_missing_category_redirects_to_list(pr25, taxonomy, monkeypatch):
    key = taxonomy.create(f"Phụ kiện bơi {taxonomy.suffix}")
    product = pr25.product()
    assert taxonomy.client.get(f"{CATEGORIES}/{key}/candidates").status_code == 200
    assert taxonomy.post(f"{CATEGORIES}/{key}/delete", confirm="yes").status_code == 303
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    response = taxonomy.add(key, product)
    assert response.status_code == 303 and urlsplit(response.headers["location"]).path == CATEGORIES
    assert "Không tìm thấy danh mục" in taxonomy.client.get(response.headers["location"]).text
    assert not category_members(pr25, key)
    delete.assert_not_awaited()


# UC-17 AC-43: Sắp xếp tên danh mục và bộ sưu tập
@pytest.mark.parametrize("collection", [False, True])
@pytest.mark.parametrize("sort", [None, "name_asc", "name_desc"])
def test_uc17_ac43_sorts_taxonomy_names(taxonomy, collection, sort):
    names = [f"Áo {taxonomy.suffix}", f"bơi {taxonomy.suffix}", f"Đồ {taxonomy.suffix}"]
    for name in reversed(names):
        taxonomy.create(name, collection=collection)
    params = {"q": taxonomy.suffix}
    if sort:
        params["sort"] = sort
    response = taxonomy.client.get(COLLECTIONS if collection else CATEGORIES, params=params)
    assert response.status_code == 200
    displayed = re.findall(r'class="taxonomy-name"[^>]*>([^<]+)</a>', response.text)
    assert displayed == (list(reversed(names)) if sort == "name_desc" else names)
    assert f'value="{sort or "name_asc"}" selected' in response.text


# UC-17 AC-44: Sắp xếp theo số sản phẩm liên kết
@pytest.mark.parametrize("collection", [False, True])
@pytest.mark.parametrize("sort", ["count_asc", "count_desc"])
def test_uc17_ac44_sorts_membership_counts(pr25, taxonomy, collection, sort):
    names = [f"{letter} {taxonomy.suffix}" for letter in "ABCD"]
    keys = [taxonomy.create(name, collection=collection) for name in names]
    products = [pr25.product(status="INACTIVE" if index == 0 else "ACTIVE") for index in range(5)]
    for key, count in zip(keys, [0, 2, 2, 5]):
        if count:
            assert taxonomy.add(key, *products[:count], collection=collection).status_code == 303
    index = COLLECTIONS if collection else CATEGORIES
    before = taxonomy.client.get(index).text
    response = taxonomy.client.get(index, params={"q": taxonomy.suffix, "sort": sort})
    assert response.status_code == 200
    displayed = re.findall(r'class="taxonomy-name"[^>]*>([^<]+)</a>', response.text)
    assert displayed == ([names[3], names[1], names[2], names[0]] if sort == "count_desc" else names)
    if collection:
        home = r'<ol id="collection-home-list"[^>]*>(.*?)</ol>'
        assert re.search(home, response.text, re.S).group(1) == re.search(home, before, re.S).group(1)


# UC-17 AC-45: Kết hợp tìm kiếm và sắp xếp
@pytest.mark.parametrize("collection", [False, True])
def test_uc17_ac45_keeps_sort_after_search_and_rename(taxonomy, collection):
    name = f"Swim {taxonomy.suffix}"
    key = taxonomy.create(name, collection=collection)
    index = COLLECTIONS if collection else CATEGORIES
    params = {"q": taxonomy.suffix, "sort": "count_desc"}
    response = taxonomy.client.get(index, params=params)
    assert 'value="count_desc" selected' in response.text
    changed = f"{name} mới"
    response = taxonomy.post(f"{index}/{key}/edit?q={taxonomy.suffix}&sort=count_desc", name=changed)
    assert response.status_code == 303
    query = parse_qs(urlsplit(response.headers["location"]).query)
    assert query["sort"] == ["count_desc"] and query["q"] == [taxonomy.suffix]
    result = taxonomy.client.get(response.headers["location"])
    assert changed in result.text and 'value="count_desc" selected' in result.text
    empty = taxonomy.client.get(index, params={"q": f"missing {taxonomy.suffix}", "sort": "count_desc"})
    assert "Không tìm thấy mục phù hợp" in empty.text and 'value="count_desc" selected' in empty.text


# UC-17 AC-47: Bỏ lọc và khôi phục sắp xếp mặc định
@pytest.mark.parametrize("collection", [False, True])
@pytest.mark.parametrize("params", [{"q": "missing"}, {"sort": "count_desc"}, {"q": "missing", "sort": "name_desc"}])
def test_uc17_ac47_clears_search_and_resets_sort(taxonomy, collection, params):
    name = f"Swim {taxonomy.suffix}"
    taxonomy.create(name, collection=collection)
    index = COLLECTIONS if collection else CATEGORIES
    response = taxonomy.client.get(index, params=params)
    assert response.status_code == 200
    reset_url = re.search(r'href="([^"]+)">Bỏ lọc</a>', response.text).group(1)
    assert reset_url == index
    reset = taxonomy.client.get(reset_url)
    assert reset.status_code == 200 and name in reset.text
    assert 'value="name_asc" selected' in reset.text
    assert 'name="q" type="search" value=""' in reset.text
    assert '>Bỏ lọc</a>' not in reset.text
