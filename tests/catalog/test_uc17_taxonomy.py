import asyncio
import re
from contextlib import ExitStack, contextmanager
from html import unescape
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import func, select

from app.main import app
from app.modules.catalog import cache, models


TAXONOMY = "/api/v1/catalog/staff/taxonomy"
CATEGORIES = f"{TAXONOMY}/categories"
COLLECTIONS = f"{TAXONOMY}/collections"


@pytest.fixture
def taxonomy(pr25):
    client = pr25.staff_client()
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


def _category_rows(response):
    assert response.status_code == 200
    return [unescape(name) for name in re.findall(r'class="taxonomy-name"[^>]*>([^<]+)</a>', response.text)]


def _collection_rows(response):
    assert response.status_code == 200
    return [unescape(name) for name in re.findall(r'class="collection-row-name"[^>]*>([^<]+)</span>', response.text)]


def _product_table(response, collection=False):
    assert response.status_code == 200
    prefix = "collection" if collection else "category"
    return re.search(rf'<table\b[^>]*id="{prefix}-products-table"[^>]*>(.*?)</table>', response.text, re.S)[1]


def _query(path):
    return parse_qs(urlsplit(unescape(path)).query)


@contextmanager
def _staff_browser(browser_type_launch_args, origin, portal_session):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**(browser_type_launch_args | {"channel": "msedge"}))
        try:
            page = browser.new_page()
            page.context.add_cookies([
                {"name": "portal_session", "value": portal_session, "url": f"{origin}/"},
            ])
            # The sort and selection controls use local JavaScript.
            page.route(re.compile(r"^https://"), lambda route: route.abort())
            yield page
        finally:
            browser.close()


@pytest.fixture
def received_product(pr25, catalog_product, taxonomy):
    product = catalog_product(f"Bikini {taxonomy.suffix}", f"Bikini {taxonomy.suffix}", "Nữ", size="M")
    with ExitStack() as cleanup:
        account_key = pr25.sql("""
            INSERT INTO identity.account (
                account_id, account_role_key, account_email, account_phone_number,
                account_hash_password, account_name, account_date_of_birth
            )
            SELECT $1, role_key, $2, $3, crypt(gen_random_uuid()::text, gen_salt('bf', 4)),
                   'Nhân viên kiểm thử UC-17', DATE '1990-01-01'
            FROM identity.role WHERE role_code = 'employee'
            RETURNING account_key
        """, f"NV-UC17{taxonomy.suffix.upper()}-19900101-0001", f"uc17-{taxonomy.suffix}@example.com",
            f"09{uuid4().int % 10**8:08d}")[0][0]
        cleanup.callback(pr25.sql, "DELETE FROM identity.account WHERE account_key = $1", account_key)
        supplier_key = pr25.sql("""
            INSERT INTO inventory.supplier (supplier_id, supplier_name, supplier_phone_number)
            SELECT 'NCC-' || suffix, $1, '0900000000' FROM generate_series(9999, 9000, -1) AS suffix
            WHERE NOT EXISTS (SELECT 1 FROM inventory.supplier WHERE supplier_id = 'NCC-' || suffix)
            LIMIT 1 RETURNING supplier_key
        """, f"Nhà cung cấp {taxonomy.suffix}")[0][0]
        cleanup.callback(pr25.sql, "DELETE FROM inventory.supplier WHERE supplier_key = $1", supplier_key)
        receipt_key = pr25.sql("""
            INSERT INTO inventory.goods_receipt (
                goods_receipt_id, goods_receipt_supplier_key, goods_receipt_account_key,
                goods_receipt_status, goods_receipt_final_price
            )
            SELECT 'PN-' || suffix, $1, $2, 'CONFIRMED', 100000
            FROM generate_series(9999, 9000, -1) AS suffix
            WHERE NOT EXISTS (SELECT 1 FROM inventory.goods_receipt WHERE goods_receipt_id = 'PN-' || suffix)
            LIMIT 1 RETURNING goods_receipt_key
        """, supplier_key, account_key)[0][0]
        cleanup.callback(pr25.sql, "DELETE FROM inventory.goods_receipt WHERE goods_receipt_key = $1", receipt_key)
        key = pr25.sql("""
            INSERT INTO inventory.goods_receipt_detail (
                goods_receipt_detail_goods_receipt_key, goods_receipt_detail_variant_key,
                goods_receipt_detail_quantity, goods_receipt_detail_unit_price, goods_receipt_detail_total_price
            )
            VALUES ($1, $2, 1, 100000, 100000) RETURNING goods_receipt_detail_key
        """, receipt_key, product.sizes["M"])[0][0]
        yield product, key


# UC-17 AC-4: Chặn tên để trống
def test_uc17_ac4_rejects_blank_name(pr25, monkeypatch):
    save = AsyncMock()
    load = AsyncMock(return_value={
        "kind": "categories", "q": "", "availability": "all", "sort": "count_desc", "items": [],
        "selected_category": None, "page": 1, "product_q": "", "product_status": "all",
        "creation_products": [], "creation_categories": [], "creation_collections": [],
    })
    monkeypatch.setitem(app.state._state, "catalog", SimpleNamespace(create_taxonomy=save, get_taxonomy_page=load))
    client = pr25.staff_client()
    for value in ("", "   "):
        response = client.post(CATEGORIES, data={"name": value}, headers=pr25.origin)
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


# UC-17 AC-12: Xóa danh mục đang có sản phẩm
def test_uc17_ac12_deletes_only_category_and_its_links(
    pr25, taxonomy, catalog_product, received_product, monkeypatch,
):
    shared, line_key = received_product
    kept_name = f"Bikini {taxonomy.suffix}"
    deleted_name = f"Phụ kiện {taxonomy.suffix}"
    sole_name = f"Kính lặn {taxonomy.suffix}"
    sole = catalog_product(sole_name, deleted_name, "Nữ")
    key = sole.category_key
    assert taxonomy.add(key, shared).status_code == 303
    assert category_members(pr25, key) == {shared.key, sole.key}
    page = taxonomy.client.get(CATEGORIES, params={"category_key": str(key)})
    assert page.status_code == 200
    dialog = re.search(r'<dialog\b[^>]*id="category-delete-confirm"[^>]*>(.*?)</dialog>', page.text, re.S)[1]
    assert deleted_name in dialog and "Các sản phẩm trong danh mục này vẫn còn" in dialog

    snapshot = """
        SELECT product.*, variant.*, receipt.*, line.*
        FROM inventory.goods_receipt_detail AS line
        JOIN inventory.goods_receipt AS receipt ON goods_receipt_key = goods_receipt_detail_goods_receipt_key
        JOIN catalog.variant AS variant ON variant_key = goods_receipt_detail_variant_key
        JOIN catalog.product AS product ON product_key = variant_product_key
        WHERE goods_receipt_detail_key = $1 AND goods_receipt_status = 'CONFIRMED'
    """
    before = pr25.sql(snapshot, line_key)
    assert len(before) == 1
    with monkeypatch.context() as patch:
        async def observe_committed_delete(*keys):
            assert keys == (cache.TAXA, cache.PRODUCTS)
            async with pr25.sessions() as db:
                assert await db.get(models.Category, key) is None
                members = await db.exec(select(models.ProductCategory).where(
                    models.ProductCategory.product_category_category_key == key,
                ))
                assert not members.all()

        invalidate = AsyncMock(side_effect=observe_committed_delete)
        patch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=invalidate))
        response = taxonomy.post(
            f"{CATEGORIES}/{key}/delete?q={taxonomy.suffix}&availability=with_products&sort=name_desc",
            confirm="yes",
        )
        invalidate.assert_awaited_once()

    assert response.status_code == 303
    location = response.headers["location"]
    assert urlsplit(location).path == CATEGORIES
    query = _query(location)
    assert query["q"] == [taxonomy.suffix] and query["availability"] == ["with_products"]
    assert query["sort"] == ["name_desc"]
    assert query.get("category_key") != [str(key)]
    redirected = taxonomy.client.get(location)
    assert _category_rows(redirected) == [kept_name]
    assert re.search(rf'<a\b[^>]*aria-current="true"[^>]*>{kept_name}</a>', redirected.text)
    assert not pr25.sql("SELECT category_key FROM catalog.category WHERE category_key = $1", key)
    assert not category_members(pr25, key)
    assert category_members(pr25, shared.category_key) == {shared.key}
    assert pr25.sql(snapshot, line_key) == before
    sole_stock = pr25.sql("""
        SELECT product_status, variant_quantity FROM catalog.product
        JOIN catalog.variant ON variant_product_key = product_key WHERE product_key = $1
    """, sole.key)
    assert [tuple(row) for row in sole_stock] == [("ACTIVE", 5)]

    search = "/api/v1/catalog/search"
    assert shared.url in taxonomy.client.get(search, params={"category": kept_name}).text
    assert sole.url in taxonomy.client.get(search, params={"q": sole_name}).text
    deleted = taxonomy.client.get(search, params={"category": deleted_name, "q": sole_name})
    assert deleted.status_code == 200 and sole.url in deleted.text
    assert "category" not in deleted.context["filters"]


# UC-17 AC-13: Xóa bộ sưu tập đang có sản phẩm
def test_uc17_ac13_deletes_only_collection_and_its_links(
    pr25, empty_home_collection_slots, taxonomy, received_product, catalog_product, monkeypatch,
):
    shared, line_key = received_product
    sole_name = f"Kính lặn {taxonomy.suffix}"
    sole = catalog_product(sole_name, f"Phụ kiện {taxonomy.suffix}", "Nữ")
    deleted_name, kept_name = (f"{name} {taxonomy.suffix}" for name in ("Hè", "Thu"))
    key = taxonomy.create(deleted_name, collection=True, home_order=2)
    kept = taxonomy.create(kept_name, collection=True, home_order=3)
    assert taxonomy.add(key, shared, sole, collection=True).status_code == 303
    assert taxonomy.add(kept, shared, collection=True).status_code == 303
    assert collection_members(pr25, key) == {shared.key, sole.key}
    page = taxonomy.client.get(COLLECTIONS, params={"q": taxonomy.suffix, "collection_key": key})
    assert page.status_code == 200
    dialog = re.search(r'<dialog\b[^>]*id="collection-delete-confirm"[^>]*>(.*?)</dialog>', page.text, re.S)[1]
    assert deleted_name in dialog and "vẫn còn trong hệ thống" in dialog
    snapshot = """
        SELECT product.*, variant.*, receipt.*, line.*
        FROM inventory.goods_receipt_detail AS line
        JOIN inventory.goods_receipt AS receipt ON goods_receipt_key = goods_receipt_detail_goods_receipt_key
        JOIN catalog.variant AS variant ON variant_key = goods_receipt_detail_variant_key
        JOIN catalog.product AS product ON product_key = variant_product_key
        WHERE goods_receipt_detail_key = $1 AND goods_receipt_status = 'CONFIRMED'
    """
    before = pr25.sql(snapshot, line_key)
    assert len(before) == 1

    cached = {}

    async def store(key, payload, *, ex):
        cached[key] = payload

    async def observe_committed_delete(*keys):
        assert keys == (cache.TAXA, cache.PRODUCTS)
        async with pr25.sessions() as db:
            assert await db.get(models.Collection, key) is None
            membership = models.ProductCollection
            rows = await db.exec(select(membership).where(membership.product_collection_collection_key == key))
            assert not rows.all()
        for cache_key in keys:
            del cached[cache_key]

    invalidate = AsyncMock(side_effect=observe_committed_delete)
    redis = SimpleNamespace(get=AsyncMock(side_effect=cached.get), set=store, delete=invalidate)
    monkeypatch.setattr(cache, "get_redis", lambda: redis)

    def home_banners():
        home = taxonomy.client.get("/", headers={"Accept": "text/html"})
        assert home.status_code == 200
        return [banner.name for banner in home.context["home"].collections]

    assert home_banners() == [deleted_name, kept_name]
    assert {cache.TAXA, cache.PRODUCTS} <= cached.keys()
    filters = {"q": taxonomy.suffix, "availability": "with_products", "home": "shown", "sort": "name_desc"}
    response = taxonomy.post(f"{COLLECTIONS}/{key}/delete?{urlencode(filters)}", confirm="yes")
    assert response.status_code == 303
    invalidate.assert_awaited_once_with(cache.TAXA, cache.PRODUCTS)
    location = response.headers["location"]
    assert urlsplit(location).path == COLLECTIONS
    query = _query(location)
    assert all(query[field] == [value] for field, value in filters.items())
    assert query.get("collection_key") != [str(key)]
    redirected = taxonomy.client.get(location)
    assert _collection_rows(redirected) == [kept_name]
    assert kept_name in re.search(r'<h2 id="collection-products-heading"[^>]*>(.*?)</h2>', redirected.text, re.S)[1]
    assert "Đã xóa bộ sưu tập" in redirected.text
    assert not collection_members(pr25, key)
    assert collection_members(pr25, kept) == {shared.key}
    assert category_members(pr25, shared.category_key) == {shared.key}
    assert category_members(pr25, sole.category_key) == {sole.key}
    assert pr25.sql(snapshot, line_key) == before
    assert home_banners() == [kept_name]
    search = "/api/v1/catalog/search"
    assert shared.url in taxonomy.client.get(search, params={"collection": kept_name}).text
    assert sole.url in taxonomy.client.get(search, params={"q": sole_name}).text


@pytest.mark.parametrize("first", ["add", "delete"])
@pytest.mark.parametrize("kind", ["categories", "collections"])
# UC-17 AC-23: Thêm sản phẩm đồng thời với xóa danh mục hoặc bộ sưu tập
def test_uc17_ac23_concurrent_add_and_delete(pr25, taxonomy, monkeypatch, first, kind):
    from app.modules.catalog.repository import CatalogRepository
    from app.modules.catalog.schemas import CatalogError, ConfirmForm, TaxonomyProductsForm

    is_collection = kind == "collections"
    label = "bộ sưu tập" if is_collection else "danh mục"
    key = taxonomy.create(f"Phụ kiện {taxonomy.suffix}", collection=is_collection)
    table = "collection" if is_collection else "category"
    members = collection_members if is_collection else category_members
    product = pr25.product()
    kept = taxonomy.create(f"Giữ nguyên {taxonomy.suffix}", collection=is_collection)
    assert taxonomy.add(kept, product, collection=is_collection).status_code == 303

    async def exercise():
        service = app.state.catalog
        operations = {
            "add": service.add_taxonomy_products(kind, key, TaxonomyProductsForm(product_key=[product.key])),
            "delete": service.delete_taxonomy(kind, key, ConfirmForm(confirm="yes")),
        }
        written, release = asyncio.Event(), asyncio.Event()
        waiter_pid = asyncio.get_running_loop().create_future()
        write_method = "add_taxonomy_products" if first == "add" else "delete_taxonomy"
        write = getattr(CatalogRepository, write_method)
        find = CatalogRepository.find_taxonomy_item

        async def hold_commit(repo, db, *args):
            result = await write(repo, db, *args)
            written.set()
            await release.wait()
            return result

        async def record_waiter(repo, db, kind, item_key, **kwargs):
            if asyncio.current_task() is waiting:
                waiter_pid.set_result((await db.exec(select(func.pg_backend_pid()))).one())
            return await find(repo, db, kind, item_key, **kwargs)

        monkeypatch.setattr(CatalogRepository, write_method, hold_commit)
        monkeypatch.setattr(CatalogRepository, "find_taxonomy_item", record_waiter)
        waiting = None
        leading = asyncio.create_task(operations.pop(first))
        try:
            await asyncio.wait_for(written.wait(), timeout=5)
            waiting = asyncio.create_task(operations.popitem()[1])
            pid = await asyncio.wait_for(waiter_pid, timeout=5)
            async with asyncio.timeout(5), pr25.sessions() as observer:
                while not (await observer.exec(select(func.cardinality(func.pg_blocking_pids(pid))))).one():
                    assert not waiting.done(), f"The second mutation must wait for the {table} lock."
                    await asyncio.sleep(0.01)
            release.set()
            if first == "add":
                assert await asyncio.wait_for(leading, timeout=5) == 1
                await asyncio.wait_for(waiting, timeout=5)
            else:
                await asyncio.wait_for(leading, timeout=5)
                with pytest.raises(CatalogError, match=f"Không tìm thấy {label}") as error:
                    await asyncio.wait_for(waiting, timeout=5)
                assert error.value.status == 404
        finally:
            release.set()
            await asyncio.gather(*(task for task in (leading, waiting) if task is not None), return_exceptions=True)
            for operation in operations.values():
                operation.close()

    asyncio.run(exercise())
    assert not pr25.sql(f"SELECT {table}_key FROM catalog.{table} WHERE {table}_key = $1", key)
    assert not members(pr25, key)
    assert members(pr25, kept) == {product.key}
    assert pr25.sql("SELECT product_key FROM catalog.product WHERE product_key = $1", product.key)


# UC-17 AC-35: Tìm danh mục theo tên
def test_uc17_ac35_searches_category_names(taxonomy):
    keyword = f"Swim {taxonomy.suffix}"
    names = [f"{keyword} Nam", f"{keyword} Nữ", f"Wetsuit {taxonomy.suffix}"]
    for name in names:
        taxonomy.create(name)
    response = taxonomy.client.get(CATEGORIES, params={"q": f"   swim   {taxonomy.suffix}  "})
    assert response.status_code == 200
    displayed = re.findall(r'class="taxonomy-name"[^>]*>([^<]+)</a>', response.text)
    assert displayed == names[:2]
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
    assert _collection_rows(page) == [hot]
    home = re.search(r'<ol id="collection-home-list"[^>]*>(.*?)</ol>', page.text, re.S)[1]
    assert hot in home and seaside in home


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
    location = response.headers["location"]
    assert urlsplit(location).path == COLLECTIONS and _query(location)["collection_key"] == [str(first)]
    assert "Đã gỡ 2 sản phẩm khỏi bộ sưu tập" in taxonomy.client.get(location).text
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
    legacy = taxonomy.client.get(f"{CATEGORIES}/{key}", params={"q": product.id, "page": 2})
    assert legacy.status_code == 303
    assert urlsplit(legacy.headers["location"]).path == CATEGORIES
    legacy_query = _query(legacy.headers["location"])
    assert legacy_query["category_key"] == [str(key)]
    assert legacy_query["product_q"] == [product.id] and legacy_query["page"] == ["2"]
    assert "q" not in legacy_query
    assert taxonomy.client.get(f"{CATEGORIES}/{key}/candidates").status_code == 200
    assert taxonomy.post(f"{CATEGORIES}/{key}/delete", confirm="yes").status_code == 303
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    response = taxonomy.add(key, product)
    assert response.status_code == 303 and urlsplit(response.headers["location"]).path == CATEGORIES
    assert "Không tìm thấy danh mục" in taxonomy.client.get(response.headers["location"]).text
    assert not category_members(pr25, key)
    delete.assert_not_awaited()


# UC-17 AC-42: Thêm sản phẩm vào mục vừa bị xóa
def test_uc17_ac42_missing_collection_returns_404_with_valid_selection(pr25, taxonomy, monkeypatch):
    name = f"Còn lại {taxonomy.suffix}"
    retained = taxonomy.create(name, collection=True)
    removed = taxonomy.create(f"Đã xóa {taxonomy.suffix}", collection=True)
    product = pr25.product()
    assert taxonomy.client.get(f"{COLLECTIONS}/{removed}/candidates").status_code == 200
    assert taxonomy.post(f"{COLLECTIONS}/{removed}/delete", confirm="yes").status_code == 303
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    response = taxonomy.post(
        f"{COLLECTIONS}/{removed}/products?q={taxonomy.suffix}&home=hidden",
        product_key=[str(product.key)],
    )
    assert response.status_code == 404
    assert response.context["selected_item"]["key"] == retained
    assert "Không tìm thấy bộ sưu tập" in response.text and name in response.text
    assert not collection_members(pr25, removed)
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
    displayed = _collection_rows(response) if collection else _category_rows(response)
    assert displayed == (list(reversed(names)) if sort == "name_desc" else names)
    assert f'value="{sort or "count_desc"}" selected' in response.text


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
    displayed = _collection_rows(response) if collection else _category_rows(response)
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
    sort = "name_desc"
    params = {"q": taxonomy.suffix, "sort": sort}
    response = taxonomy.client.get(index, params=params)
    assert f'value="{sort}" selected' in response.text
    changed = f"{name} mới"
    if not collection:
        params.update(availability="empty", product_q="SP-0001", product_status="inactive", page=2)
    else:
        params.update(availability="empty", home="hidden", product_q="SP-0001", product_status="inactive")
    response = taxonomy.post(f"{index}/{key}/edit?{urlencode(params)}", name=changed)
    assert response.status_code == 303
    location = response.headers["location"]
    query = _query(location)
    for field, value in params.items():
        assert query[field] == [str(value)]
    assert urlsplit(location).path == index
    assert query["collection_key" if collection else "category_key"] == [str(key)]
    result = taxonomy.client.get(response.headers["location"])
    assert changed in result.text and f'value="{sort}" selected' in result.text
    empty = taxonomy.client.get(index, params={"q": f"missing {taxonomy.suffix}", "sort": sort})
    assert "Không tìm thấy mục phù hợp" in empty.text and f'value="{sort}" selected' in empty.text


# UC-17 AC-46: Đổi sắp xếp tự cập nhật danh sách
@pytest.mark.parametrize("collection", [False, True])
def test_uc17_ac46_sort_change_submits_current_search(
    pr25, taxonomy, live_server, browser_type_launch_args, collection,
):
    from playwright.sync_api import expect

    search = f"Bikini {taxonomy.suffix}"
    first, second, excluded = f"{search} Áo", f"{search} Bơi", f"Phụ kiện {taxonomy.suffix}"
    first_key, second_key, excluded_key = [taxonomy.create(name, collection=collection) for name in (first, second, excluded)]
    products = [pr25.product() for _ in range(11)]
    assert taxonomy.add(first_key, *products, collection=collection).status_code == 303
    assert taxonomy.add(second_key, products[0], collection=collection).status_code == 303
    assert taxonomy.add(excluded_key, products[0], collection=collection).status_code == 303
    prefix = "collection" if collection else "category"
    index = COLLECTIONS if collection else CATEGORIES
    filters = {
        "q": taxonomy.suffix, "availability": "with_products", "sort": "count_desc",
        f"{prefix}_key": str(first_key), "product_q": "Sobie Test", "product_status": "active",
    }
    if collection:
        filters["home"] = "hidden"
    with _staff_browser(browser_type_launch_args, live_server, taxonomy.client.cookies["portal_session"]) as page:
        assert page.goto(
            f"{live_server}{index}?{urlencode({**filters, 'page': 2})}", wait_until="domcontentloaded",
        ).status == 200
        pagination = page.get_by_role("navigation", name="Phân trang sản phẩm").locator('[aria-current="page"]')
        expect(pagination).to_have_text("2")
        page.locator("#taxonomy-q").fill(search)
        page.locator("#taxonomy-sort").select_option("name_desc")
        expect(page.locator(f"#{prefix}-list .taxonomy-name")).to_have_text([second, first])
        expect(pagination).to_have_text("2" if collection else "1")
        query = _query(page.url)
    for name, value in {**filters, "q": search, "sort": "name_desc"}.items():
        assert query[name] == [value]


# UC-17 AC-47: Bỏ lọc và khôi phục sắp xếp mặc định
@pytest.mark.parametrize("collection", [False, True])
@pytest.mark.parametrize("mode", ["search", "sort", "both"])
def test_uc17_ac47_clears_search_and_resets_sort(taxonomy, collection, mode):
    name = f"Swim {taxonomy.suffix}"
    key = taxonomy.create(name, collection=collection)
    index = COLLECTIONS if collection else CATEGORIES
    default_sort = "count_desc"
    params = {}
    if mode in ("search", "both"):
        params["q"] = "missing"
    if mode in ("sort", "both"):
        params["sort"] = "name_asc" if collection else "name_desc"
    if not collection:
        params.update(category_key=str(key), product_q="SP-0001", product_status="inactive")
    else:
        params.update(collection_key=str(key), product_q="SP-0001", product_status="inactive")
        if mode != "search":
            params.update(availability="empty", home="hidden")
    response = taxonomy.client.get(index, params=params)
    assert response.status_code == 200
    reset_url = re.search(r'href="([^"]+)">Bỏ lọc</a>', response.text).group(1)
    assert urlsplit(reset_url).path == index
    reset_query = _query(reset_url)
    assert "q" not in reset_query and reset_query.get("sort", [default_sort]) == [default_sort]
    assert reset_query.get("availability", ["all"]) == ["all"]
    assert reset_query.get("page", ["1"]) == ["1"]
    assert reset_query["product_q"] == ["SP-0001"] and reset_query["product_status"] == ["inactive"]
    if collection:
        assert reset_query.get("home", ["all"]) == ["all"]
        assert reset_query.get("collection_page", ["1"]) == ["1"]
    if mode == "sort":
        assert reset_query["collection_key" if collection else "category_key"] == [str(key)]
    reset = taxonomy.client.get(unescape(reset_url))
    assert reset.status_code == 200 and name in reset.text
    assert f'value="{default_sort}" selected' in reset.text
    assert re.search(r'<input\b(?=[^>]*\bname="q")(?=[^>]*\btype="search")(?=[^>]*\bvalue="")[^>]*>', reset.text)
    assert '>Bỏ lọc</a>' not in reset.text


# UC-17 AC-48: Popup thêm danh mục có sản phẩm ở cả hai trạng thái
def test_uc17_ac48_category_creation_popup(pr25, taxonomy):
    products = [pr25.product(status=status) for status in ("ACTIVE", "INACTIVE")]
    response = taxonomy.client.get(CATEGORIES)
    assert response.status_code == 200
    assert re.search(r'<button\b[^>]*\bdata-category-create-open\b[^>]*>\+ Thêm danh mục</button>', response.text)
    assert 'id="category-create-dialog"' in response.text
    assert 'id="category-product-search"' in response.text and 'id="category-product-filter"' in response.text
    assert all(f'aria-label="Chọn {product.id}"' in response.text for product in products)


# UC-17 AC-49: Tạo danh mục và liên kết trong cùng transaction, hoặc danh mục rỗng
@pytest.mark.parametrize("with_products", [False, True])
def test_uc17_ac49_creates_category_with_initial_products(pr25, taxonomy, received_product, monkeypatch, with_products):
    first, _ = received_product
    second = pr25.product(status="INACTIVE")
    previous = {product.key: pr25.sql("SELECT product_category_category_key FROM catalog.product_category WHERE product_category_product_key = $1", product.key) for product in (first, second)}
    name = f"Popup {taxonomy.suffix}"
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    try:
        data = {"name": name, "product_key": [str(first.key), str(second.key), str(first.key)] if with_products else []}
        filters = {
            "q": "Popup", "sort": "name_desc", "availability": "with_products" if with_products else "empty",
            "product_q": first.id, "product_status": "active",
        }
        response = taxonomy.post(f"{CATEGORIES}?{urlencode(filters)}&page=2", **data)
        assert response.status_code == 303
        key = pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = $1", name)[0][0]
        assert category_members(pr25, key) == ({first.key, second.key} if with_products else set())
        for product in (first, second):
            current = pr25.sql("SELECT product_category_category_key FROM catalog.product_category WHERE product_category_product_key = $1 AND product_category_category_key != $2", product.key, key)
            assert set(map(tuple, current)) == set(map(tuple, previous[product.key]))
        delete.assert_awaited_once_with(cache.TAXA, cache.PRODUCTS)
        location = response.headers["location"]
        assert urlsplit(location).path == CATEGORIES
        query = _query(location)
        assert query["created"] == ["1"] and query["category_key"] == [str(key)]
        assert query.get("page", ["1"]) == ["1"]
        for field, value in filters.items():
            assert query[field] == [value]
    finally:
        pr25.sql("DELETE FROM catalog.product_category WHERE product_category_category_key IN (SELECT category_key FROM catalog.category WHERE category_name = $1)", name)
        pr25.sql("DELETE FROM catalog.category WHERE category_name = $1", name)


# UC-17 AC-50: Lỗi sau khi ghi liên kết phải rollback cả danh mục và liên kết
@pytest.mark.parametrize("missing_product", [False, True])
def test_uc17_ac50_creation_rolls_back_all(pr25, taxonomy, monkeypatch, missing_product):
    from app.modules.catalog.repository import CatalogRepository

    product = pr25.product()
    name = f"Rollback popup {taxonomy.suffix}"
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    if not missing_product:
        original = CatalogRepository.add_taxonomy_products

        async def fail_after_insert(repo, db, kind, key, keys):
            await original(repo, db, kind, key, keys)
            raise SQLAlchemyError("Simulated membership write failure")

        monkeypatch.setattr(CatalogRepository, "add_taxonomy_products", fail_after_insert)
    keys = [str(product.key), str(uuid4())] if missing_product else [str(product.key)]
    before = pr25.sql("SELECT product_category_category_key FROM catalog.product_category WHERE product_category_product_key = $1", product.key)
    response = taxonomy.post(CATEGORIES, name=name, product_key=keys)
    assert response.status_code == (404 if missing_product else 503)
    assert not pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = $1", name)
    after = pr25.sql("SELECT product_category_category_key FROM catalog.product_category WHERE product_category_product_key = $1", product.key)
    assert after == before
    assert 'data-reopen="true"' in response.text
    delete.assert_not_awaited()


# UC-17 AC-51: Giữ tên và checkbox đã chọn khi tên không hợp lệ
@pytest.mark.parametrize("invalid", ["blank", "duplicate", "long"])
def test_uc17_ac51_creation_error_keeps_selection(pr25, taxonomy, invalid):
    existing = f"Popup {taxonomy.suffix}"
    taxonomy.create(existing)
    product = pr25.product()
    name = {"blank": "", "duplicate": existing, "long": "x" * 256}[invalid]
    response = taxonomy.post(CATEGORIES, name=name, product_key=[str(product.key)])
    assert response.status_code == (409 if invalid == "duplicate" else 400)
    assert 'data-reopen="true"' in response.text
    assert f'value="{name}"' in response.text
    assert f'value="{product.key}" aria-label="Chọn {product.id}" checked' in response.text
    assert 'id="taxonomy-create-name-error" role="alert"' in response.text


# UC-17 AC-52: Popup có đầy đủ bộ sưu tập và thành viên để lọc sản phẩm
def test_uc17_ac52_popup_exposes_collection_memberships(pr25, taxonomy):
    names = [f"{label} {taxonomy.suffix}" for label in ("Bộ thứ nhất", "Bộ thứ hai", "Bộ rỗng")]
    keys = [taxonomy.create(name, collection=True) for name in names]
    first, shared, second, outside = [pr25.product(status="INACTIVE" if index == 1 else "ACTIVE") for index in range(4)]
    assert taxonomy.add(keys[0], first, shared, collection=True).status_code == 303
    assert taxonomy.add(keys[1], shared, second, collection=True).status_code == 303
    response = taxonomy.client.get(CATEGORIES)
    assert response.status_code == 200
    assert 'id="category-collection-filter"' in response.text
    assert '<option value="">Tất cả bộ sưu tập</option>' in response.text
    assert all(f'<option value="{key}">{name}</option>' in response.text for key, name in zip(keys, names))
    memberships = {}
    for match in re.finditer(r'<li data-category-product\b([^>]*)>.*?<input[^>]*name="product_key"[^>]*value="([^"]+)"', response.text, re.S):
        attrs, product_key = match.groups()
        members = re.search(r'data-collections="([^"]*)"', attrs).group(1)
        memberships[product_key] = set(filter(None, members.split(',')))
    assert memberships[str(first.key)] == {str(keys[0])}
    assert memberships[str(shared.key)] == {str(keys[0]), str(keys[1])}
    assert memberships[str(second.key)] == {str(keys[1])}
    assert memberships[str(outside.key)] == set()


# UC-17 AC-53: Popup giữ đúng dữ liệu liên kết rỗng cho hai bộ lọc
@pytest.mark.parametrize("has_category,has_collection", [(False, False), (True, False), (False, True), (True, True)])
def test_uc17_ac53_unassigned_taxonomy_filters(pr25, taxonomy, has_category, has_collection):
    product = pr25.product()
    if not has_category:
        pr25.sql("DELETE FROM catalog.product_category WHERE product_category_product_key = $1", product.key)
    if has_collection:
        key = taxonomy.create(f"Bộ {taxonomy.suffix}", collection=True)
        assert taxonomy.add(key, product, collection=True).status_code == 303
    response = taxonomy.client.get(CATEGORIES)
    assert response.status_code == 200
    assert '<option value="none">Chưa thuộc danh mục nào</option>' in response.text
    assert '<option value="none">Chưa thuộc bộ sưu tập nào</option>' in response.text
    row = next(match for match in re.finditer(r'<li data-category-product\b([^>]*)>.*?<input[^>]*name="product_key"[^>]*value="([^"]+)"', response.text, re.S) if match.group(2) == str(product.key))
    assert bool(re.search(r'data-categories="([^"]*)"', row.group(1)).group(1)) is has_category
    assert bool(re.search(r'data-collections="([^"]*)"', row.group(1)).group(1)) is has_collection


# UC-17 AC-58: Danh mục mở mặc định theo số sản phẩm giảm dần
def test_uc17_ac58_categories_default_to_descending_counts(pr25, taxonomy):
    names = [f"{name} {taxonomy.suffix}" for name in ("Phụ kiện", "Water sport Nữ", "Bơi", "Áo", "Ao", "Trống")]
    keys = [taxonomy.create(name) for name in names]
    counts = [97, 31, 26, 26, 26, 0]
    with ExitStack() as cleanup:
        product_keys = [row[0] for row in pr25.sql("""
            INSERT INTO catalog.product (product_id, product_name, product_status, product_gender_key)
            SELECT 'SP-' || number, 'UC17 ' || number,
                   CASE WHEN number % 2 = 0 THEN 'ACTIVE' ELSE 'INACTIVE' END, gender_key
            FROM generate_series(9999, 9000, -1) AS number
            CROSS JOIN (SELECT gender_key FROM catalog.gender LIMIT 1) AS gender
            WHERE NOT EXISTS (SELECT 1 FROM catalog.product WHERE product_id = 'SP-' || number)
            LIMIT 97 RETURNING product_key
        """)]
        cleanup.callback(pr25.sql, "DELETE FROM catalog.product WHERE product_key = ANY($1::uuid[])", product_keys)
        assert len(product_keys) == 97
        for key, count in zip(keys, counts):
            pr25.sql("""
                INSERT INTO catalog.product_category (product_category_category_key, product_category_product_key)
                SELECT $1, product_key FROM unnest($2::uuid[]) AS product_key
            """, key, product_keys[:count])

        category_keys = dict(zip(names, keys))
        expected = [*names[:2], *sorted(names[3:5], key=category_keys.__getitem__), names[2], names[5]]
        initial = taxonomy.client.get(CATEGORIES, params={"q": taxonomy.suffix})
        assert _category_rows(initial) == expected
        assert {item["name"]: item["product_count"] for item in initial.context["items"]} == dict(zip(names, counts))
        assert initial.context["selected_category"]["key"] == keys[0]
        assert 'value="count_desc" selected' in initial.text
        filtered = taxonomy.client.get(CATEGORIES, params={
            "q": taxonomy.suffix, "availability": "empty", "category_key": str(keys[0]), "page": 4,
        })
        assert _category_rows(filtered) == [names[-1]]
        assert filtered.context["selected_category"]["key"] == keys[-1]
        assert filtered.context["page"] == 1


# UC-17 AC-59: Lọc hai khung Danh mục độc lập
def test_uc17_ac59_filters_each_category_pane_independently(pr25, taxonomy, catalog_product):
    names = [f"{name} {taxonomy.suffix}" for name in ("Đã chọn", "Khác", "Trống")]
    active = catalog_product(f"Bikini dài {taxonomy.suffix}", names[0], "Nữ", price=590_000)
    inactive = catalog_product(f"Bikini ngắn {taxonomy.suffix}", names[0], "Nữ")
    pr25.sql("UPDATE catalog.product SET product_status = 'INACTIVE' WHERE product_key = $1", inactive.key)
    outside = catalog_product(f"Bikini chéo {taxonomy.suffix}", names[1], "Nữ")
    empty = taxonomy.create(names[2])
    params = {
        "q": taxonomy.suffix, "availability": "with_products", "sort": "name_asc",
        "category_key": str(active.category_key), "product_q": "bikini",
    }
    all_products = taxonomy.client.get(CATEGORIES, params=params)
    assert _category_rows(all_products) == names[:2]
    assert "2 sản phẩm trong danh mục" in all_products.text
    all_rows = _product_table(all_products)
    assert active.id in all_rows and inactive.id in all_rows and outside.id not in all_rows
    assert "590.000 ₫" in all_rows, (
        all_products.context["products"], re.findall(r'<td class="numeric">(.*?)</td>', all_rows, re.S),
    )
    assert {"Đang bán", "Ngừng bán"} <= set(re.findall(r"Đang bán|Ngừng bán", all_rows))
    assert f"/api/v1/catalog/staff/products/{active.key}/edit" in all_rows

    filtered_by_name = taxonomy.client.get(CATEGORIES, params={**params, "product_status": "active"})
    assert _category_rows(filtered_by_name) == names[:2]
    assert "2 sản phẩm trong danh mục" in filtered_by_name.text
    assert re.search(r"1\s*–\s*1\s+trong 1 sản phẩm", filtered_by_name.text)
    assert active.id in _product_table(filtered_by_name) and inactive.id not in _product_table(filtered_by_name)

    filtered_by_code = taxonomy.client.get(CATEGORIES, params={
        **params, "product_q": inactive.id.lower(), "product_status": "inactive",
    })
    assert _category_rows(filtered_by_code) == names[:2]
    assert inactive.id in _product_table(filtered_by_code) and active.id not in _product_table(filtered_by_code)
    no_products = taxonomy.client.get(CATEGORIES, params={**params, "product_q": outside.id})
    assert "Không tìm thấy sản phẩm phù hợp" in no_products.text and "2 sản phẩm trong danh mục" in no_products.text
    empty_category = taxonomy.client.get(CATEGORIES, params={
        **params, "availability": "empty", "category_key": str(empty),
    })
    assert _category_rows(empty_category) == [names[2]]
    assert "Danh mục chưa có sản phẩm" in empty_category.text
    no_categories = taxonomy.client.get(CATEGORIES, params={**params, "q": f"không có {taxonomy.suffix}"})
    assert _category_rows(no_categories) == []
    assert "Không tìm thấy mục phù hợp" in no_categories.text
    assert "Chọn danh mục để xem sản phẩm" in no_categories.text


# UC-17 AC-60: Phân trang sản phẩm trong danh mục
def test_uc17_ac60_lists_ten_products_and_clamps_after_removal(pr25, taxonomy):
    key = taxonomy.create(f"Áo {taxonomy.suffix}")
    products = [pr25.product() for _ in range(12)]
    assert taxonomy.add(key, *products).status_code == 303
    filters = {
        "q": taxonomy.suffix, "availability": "with_products", "sort": "name_asc",
        "category_key": str(key), "product_q": "Sobie Test", "product_status": "active",
    }
    first = taxonomy.client.get(CATEGORIES, params=filters)
    page_one_ids = set(re.findall(r"\bSP-\d{4}\b", _product_table(first)))
    assert len(page_one_ids) == 10
    assert re.search(r"1\s*–\s*10\s+trong 12 sản phẩm", first.text)
    second_href = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*>\s*2\s*</a>', first.text)[1]
    assert _query(second_href) == {**{name: [value] for name, value in filters.items()}, "page": ["2"]}
    second = taxonomy.client.get(unescape(second_href))
    page_two_ids = set(re.findall(r"\bSP-\d{4}\b", _product_table(second)))
    assert len(page_two_ids) == 2 and not page_one_ids & page_two_ids
    assert page_one_ids | page_two_ids == {item.id for item in products}
    assert re.search(r"11\s*–\s*12\s+trong 12 sản phẩm", second.text)
    assert re.search(r'aria-current="page"[^>]*>\s*2\s*<', second.text)

    remove = taxonomy.post(
        f"{CATEGORIES}/{key}/products/remove?{urlencode({**filters, 'page': 2})}",
        product_key=[str(item.key) for item in products if item.id in page_two_ids], confirm="yes",
    )
    assert remove.status_code == 303
    location = remove.headers["location"]
    query = _query(location)
    for name, value in filters.items():
        assert query[name] == [value]
    assert query["removed"] == ["2"]
    clamped = taxonomy.client.get(location)
    assert set(re.findall(r"\bSP-\d{4}\b", _product_table(clamped))) == page_one_ids
    assert re.search(r"1\s*–\s*10\s+trong 10 sản phẩm", clamped.text)
    assert not re.search(r'aria-current="page"[^>]*>\s*2\s*<', clamped.text)


# UC-17 AC-61: Chọn và gỡ nhiều sản phẩm trong danh mục
def test_uc17_ac61_selects_page_and_removes_only_checked_products(
    pr25, taxonomy, live_server, browser_type_launch_args,
):
    from playwright.sync_api import expect

    name = f"Áo {taxonomy.suffix}"
    key = taxonomy.create(name)
    products = [pr25.product() for _ in range(11)]
    assert taxonomy.add(key, *products).status_code == 303
    filters = urlencode({
        "q": taxonomy.suffix, "availability": "with_products", "sort": "name_desc",
        "category_key": key, "product_q": "Sobie Test", "product_status": "active",
    })
    with _staff_browser(browser_type_launch_args, live_server, taxonomy.client.cookies["portal_session"]) as page:
        assert page.goto(f"{live_server}{CATEGORIES}?{filters}", wait_until="domcontentloaded").status == 200
        table = page.locator("#category-products-table")
        select_all = table.get_by_role("checkbox", name="Chọn tất cả sản phẩm trên trang này")
        rows = table.locator('input[name="product_key"]')
        bar = page.locator(".category-selection-bar")
        pagination = page.locator(".category-pagination")
        expect(rows).to_have_count(10)
        select_all.press("Space")
        expect(table.locator('input[name="product_key"]:checked')).to_have_count(10)
        expect(bar).to_contain_text("Đã chọn 10 sản phẩm")
        rows.first.uncheck()
        expect(select_all).to_have_js_property("indeterminate", True)
        bar.get_by_role("button", name="Bỏ chọn").click()
        expect(bar).to_be_hidden()
        expect(table.locator('input[name="product_key"]:checked')).to_have_count(0)

        rows.first.check()
        pagination.get_by_role("link", name="Trang 2", exact=True).click()
        expect(rows).to_have_count(1)
        expect(bar).to_be_hidden()
        rows.first.check()
        status = page.locator("#category-product-status")
        status.get_by_role("link", name="Tất cả").click()
        expect(rows).to_have_count(10)
        expect(table.locator('input[name="product_key"]:checked')).to_have_count(0)
        expect(pagination.locator('[aria-current="page"]')).to_have_text("1")
        status.get_by_role("link", name="Đang bán").click()
        checked = [rows.nth(i).get_attribute("value") for i in (1, 3)]
        rows.nth(1).check()
        rows.nth(3).check()
        expect(bar).to_contain_text("Đã chọn 2 sản phẩm")
        bar.get_by_role("button", name="Gỡ khỏi danh mục").click()
        dialog = page.locator("#category-remove-confirm")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Gỡ khỏi danh mục").click()
        expect(page.locator("#category-products")).to_contain_text("9 sản phẩm trong danh mục")
        expect(bar).to_be_hidden()
        assert _query(page.url)["category_key"] == [str(key)]
        assert _query(page.url)["product_status"] == ["active"]

    assert {str(item) for item in category_members(pr25, key)} == {str(item.key) for item in products} - set(checked)
    assert {str(row[0]) for row in pr25.sql("""
        SELECT product_key FROM catalog.product WHERE product_key::text = ANY($1::text[])
    """, checked)} == set(checked)


# UC-17 AC-62: Danh sách Bộ sưu tập mặc định theo số sản phẩm và lọc vị trí Trang chủ
def test_uc17_ac62_sorts_collection_counts_before_paging_and_filters_home(
    pr25, empty_home_collection_slots, taxonomy,
):
    names = [f"{name} {taxonomy.suffix}" for name in ("Phụ kiện", "Bơi", "Áo", "Ao", "Water sport", "Cát", "Đá", "Sóng")]
    positions = {0: 1, 2: 2, 5: 4}
    keys = [taxonomy.create(name, collection=True, home_order=positions.get(i)) for i, name in enumerate(names)]
    products = [pr25.product(status="INACTIVE" if i < 3 else "ACTIVE") for i in range(5)]
    counts = (5, 3, 3, 3, 1, 0, 0, 0)
    for key, count in zip(keys, counts):
        if count:
            assert taxonomy.add(key, *products[:count], collection=True).status_code == 303

    ties = [names[index] for index in sorted((2, 3), key=keys.__getitem__)]
    expected = [names[0], *ties, names[1], *names[4:]]
    filters = {"q": taxonomy.suffix}
    first = taxonomy.client.get(COLLECTIONS, params=filters)
    assert _collection_rows(first) == expected[:7]
    assert 'value="count_desc" selected' in first.text
    assert "1–7 trong 8 bộ sưu tập" in first.text
    assert "5 sản phẩm" in first.text and "Trang chủ #1" in first.text
    assert {item["name"]: item["product_count"] for item in first.context["items"]} == {
        name: count for name, count in zip(names, counts) if name in expected[:7]
    }
    second = taxonomy.client.get(COLLECTIONS, params={**filters, "collection_page": 2})
    assert _collection_rows(second) == expected[7:]
    assert "8–8 trong 8 bộ sưu tập" in second.text
    shown = taxonomy.client.get(COLLECTIONS, params={**filters, "home": "shown"})
    assert _collection_rows(shown) == [names[index] for index in positions]
    assert "Trang chủ #4" in shown.text
    hidden = taxonomy.client.get(COLLECTIONS, params={
        **filters, "home": "hidden", "collection_key": keys[0], "availability": "with_products", "page": 2,
    })
    hidden_names = [name for name in expected[:5] if name not in (names[0], names[2])]
    assert _collection_rows(hidden) == hidden_names
    assert hidden.context["selected_item"]["name"] == hidden_names[0] and hidden.context["page"] == 1
    assert re.search(r'<a class="taxonomy-name"[^>]*aria-current="true"', hidden.text)
    empty = taxonomy.client.get(COLLECTIONS, params={**filters, "home": "shown", "availability": "empty"})
    assert _collection_rows(empty) == [names[5]]
    assert "Bộ sưu tập chưa có sản phẩm" in empty.text
    absent = taxonomy.client.get(COLLECTIONS, params={**filters, "q": f"Không có {taxonomy.suffix}"})
    assert _collection_rows(absent) == []
    assert "Không tìm thấy mục phù hợp" in absent.text
    assert "Chọn bộ sưu tập để xem sản phẩm" in absent.text


# UC-17 AC-63: Lọc và phân trang độc lập ở hai khung Bộ sưu tập
def test_uc17_ac63_collection_paginates_seven_collections_and_ten_products(pr25, taxonomy, catalog_product):
    names = [f"{letter} {taxonomy.suffix}" for letter in "ABCDEFGHI"]
    keys = [taxonomy.create(name, collection=True) for name in names]
    products = [pr25.product(variants=(("M", 590_000, 5, "ACTIVE"),)) for _ in range(12)]
    inactive = pr25.product(status="INACTIVE")
    other = catalog_product(f"Sobie Test Khác {taxonomy.suffix}", f"Bikini {taxonomy.suffix}", "Nữ")
    assert taxonomy.add(keys[-2], *products, inactive, collection=True).status_code == 303
    assert taxonomy.add(keys[-1], other, collection=True).status_code == 303
    filters = {
        "q": taxonomy.suffix, "sort": "name_asc", "home": "hidden",
        "product_q": "sobie test", "product_status": "active",
    }
    first = taxonomy.client.get(COLLECTIONS, params=filters)
    assert _collection_rows(first) == names[:7]
    left = re.search(r'<nav\b[^>]*aria-label="Phân trang bộ sưu tập"[^>]*>(.*?)</nav>', first.text, re.S)[1]
    second_left_href = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*aria-label="Trang 2"', left)[1]
    assert _query(second_left_href) == {
        **{name: [value] for name, value in filters.items()}, "collection_page": ["2"], "page": ["1"],
    }

    second_left = taxonomy.client.get(unescape(second_left_href))
    assert _collection_rows(second_left) == names[7:]
    assert "8–9 trong 9 bộ sưu tập" in second_left.text
    assert "13 sản phẩm" in second_left.text
    assert "1–10 trong 12 sản phẩm" in second_left.text
    table = _product_table(second_left, collection=True)
    first_ids = set(re.findall(r"\bSP-\d{4}\b", table))
    assert len(first_ids) == 10 and inactive.id not in first_ids and other.id not in first_ids
    assert "590.000 ₫" in table and "Chi tiết →" in table
    right = re.search(r'<nav\b[^>]*aria-label="Phân trang sản phẩm"[^>]*>(.*?)</nav>', second_left.text, re.S)[1]
    second_right_href = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*aria-label="Trang 2"', right)[1]
    assert _query(second_right_href) == {
        **{name: [value] for name, value in filters.items()},
        "collection_key": [str(keys[-2])], "collection_page": ["2"], "page": ["2"],
    }
    second_right = taxonomy.client.get(unescape(second_right_href))
    assert _collection_rows(second_right) == names[7:]
    assert "11–12 trong 12 sản phẩm" in second_right.text
    second_ids = set(re.findall(r"\bSP-\d{4}\b", _product_table(second_right, collection=True)))
    assert len(second_ids) == 2 and not first_ids & second_ids
    assert first_ids | second_ids == {product.id for product in products}

    inactive_only = taxonomy.client.get(COLLECTIONS, params={
        **filters, "collection_key": keys[-2], "collection_page": 2,
        "product_q": inactive.id.lower(), "product_status": "inactive",
    })
    assert _collection_rows(inactive_only) == names[7:]
    assert "13 sản phẩm" in inactive_only.text and "1–1 trong 1 sản phẩm" in inactive_only.text
    table = _product_table(inactive_only, collection=True)
    assert inactive.id in table and "Ngừng bán" in table and other.id not in table
    no_products = taxonomy.client.get(COLLECTIONS, params={
        **filters, "collection_key": keys[-2], "collection_page": 2, "product_q": other.id,
    })
    assert _collection_rows(no_products) == names[7:]
    assert "13 sản phẩm" in no_products.text and "Không tìm thấy sản phẩm phù hợp" in no_products.text


# UC-17 AC-64: URL chi tiết cũ chuyển về khung sản phẩm Bộ sưu tập
def test_uc17_ac64_legacy_collection_detail_redirects_to_selected_collection(pr25, taxonomy):
    name = f"Bộ lưu trữ {taxonomy.suffix}"
    key = taxonomy.create(name, collection=True)
    products = [pr25.product() for _ in range(11)]
    assert taxonomy.add(key, *products, collection=True).status_code == 303
    response = taxonomy.client.get(f"{COLLECTIONS}/{key}", params={"q": "Sobie Test", "page": 2})
    assert response.status_code == 303
    location = response.headers["location"]
    assert urlsplit(location).path == COLLECTIONS
    assert _query(location) == {"collection_key": [str(key)], "product_q": ["Sobie Test"], "page": ["2"]}
    page = taxonomy.client.get(location)
    assert name in _collection_rows(page)
    assert "11–11 trong 11 sản phẩm" in page.text
    assert len(set(re.findall(r"\bSP-\d{4}\b", _product_table(page, collection=True)))) == 1


# UC-17 AC-65: Chọn và gỡ nhiều sản phẩm trong bộ sưu tập
def test_uc17_ac65_selects_current_collection_product_page_and_removes_only_checked(
    pr25, taxonomy, live_server, browser_type_launch_args,
):
    from playwright.sync_api import expect

    name, kept_name = (f"{label} {taxonomy.suffix}" for label in ("Áo", "Áo khác"))
    key, kept = (taxonomy.create(label, collection=True) for label in (name, kept_name))
    products = [pr25.product() for _ in range(11)]
    assert taxonomy.add(key, *products, collection=True).status_code == 303
    assert taxonomy.add(kept, *products, collection=True).status_code == 303
    filters = {
        "q": taxonomy.suffix, "availability": "with_products", "home": "hidden",
        "collection_key": str(key), "product_q": "Sobie Test", "product_status": "active",
    }
    with _staff_browser(browser_type_launch_args, live_server, taxonomy.client.cookies["portal_session"]) as page:
        assert page.goto(f"{live_server}{COLLECTIONS}?{urlencode(filters)}", wait_until="domcontentloaded").status == 200
        pane = page.locator("#collection-products")
        table = pane.locator("#collection-products-table")
        rows = table.locator('input[name="product_key"]')
        checked = table.locator('input[name="product_key"]:checked')
        select_all = table.get_by_role("checkbox", name="Chọn tất cả sản phẩm trên trang này")
        bar = pane.locator(".category-selection-bar")
        pagination = pane.get_by_role("navigation", name="Phân trang sản phẩm")
        expect(rows).to_have_count(10)
        select_all.press("Space")
        expect(checked).to_have_count(10)
        expect(bar).to_contain_text("Đã chọn 10 sản phẩm")
        rows.first.uncheck()
        expect(select_all).to_have_js_property("indeterminate", True)
        expect(table.locator("tr.is-selected")).to_have_count(9)
        bar.get_by_role("button", name="Bỏ chọn").press("Enter")
        expect(bar).to_be_hidden()
        expect(checked).to_have_count(0)

        rows.first.check()
        pagination.get_by_role("link", name="Trang 2", exact=True).press("Enter")
        expect(rows).to_have_count(1)
        expect(checked).to_have_count(0)
        rows.first.check()
        page.locator("#collection-list .taxonomy-name").filter(has_text=kept_name).press("Enter")
        expect(rows).to_have_count(10)
        expect(checked).to_have_count(0)
        assert _query(page.url)["collection_key"] == [str(kept)]
        rows.first.check()
        status = pane.locator("#collection-product-status")
        status.get_by_role("link", name="Tất cả").press("Enter")
        expect(checked).to_have_count(0)
        status.get_by_role("link", name="Đang bán").press("Enter")
        removed = [rows.nth(index).get_attribute("value") for index in (1, 3)]
        rows.nth(1).check()
        rows.nth(3).check()
        expect(bar).to_contain_text("Đã chọn 2 sản phẩm")
        bar.get_by_role("button", name="Gỡ khỏi bộ sưu tập").press("Enter")
        dialog = page.locator("#collection-remove-confirm")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button", name="Gỡ khỏi bộ sưu tập").press("Enter")
        expect(pane).to_contain_text("9 sản phẩm")
        expect(bar).to_be_hidden()
        assert all(_query(page.url)[field] == [value] for field, value in {**filters, "collection_key": str(kept)}.items())

    all_keys = {str(product.key) for product in products}
    assert {str(item) for item in collection_members(pr25, kept)} == all_keys - set(removed)
    assert {str(item) for item in collection_members(pr25, key)} == all_keys


# UC-17 AC-66: Giữ bộ hợp lệ và cập nhật hai khung sau khi ghi
def test_uc17_ac66_collection_membership_writes_update_sort_and_clamp_right_page(pr25, taxonomy):
    names = [f"{label} {taxonomy.suffix}" for label in ("Áo", "Bơi")]
    destination, source = (taxonomy.create(name, collection=True) for name in names)
    products = [pr25.product() for _ in range(12)]
    assert taxonomy.add(source, *products, collection=True).status_code == 303
    assert taxonomy.add(destination, *products[:10], collection=True).status_code == 303
    filters = {
        "q": taxonomy.suffix, "availability": "with_products", "home": "hidden", "page": 2,
        "collection_key": str(destination), "product_q": "Sobie Test", "product_status": "active",
    }
    candidate_url = f"{COLLECTIONS}/{destination}/candidates"
    eligible = taxonomy.client.get(candidate_url, params={"q": products[-1].id}, headers={"HX-Request": "true"})
    assert eligible.status_code == 200 and "<html" not in eligible.text and products[-1].id in eligible.text
    existing = taxonomy.client.get(candidate_url, params={"q": products[0].id}, headers={"HX-Request": "true"})
    assert existing.status_code == 200 and products[0].id not in existing.text
    query = urlencode(filters)
    added = taxonomy.post(f"{COLLECTIONS}/{destination}/products?{query}",
                          product_key=[str(item.key) for item in products[10:]])
    assert added.status_code == 303 and urlsplit(added.headers["location"]).path == COLLECTIONS
    assert all(_query(added.headers["location"])[field] == [str(value)] for field, value in filters.items())
    updated = taxonomy.client.get(added.headers["location"])
    assert _collection_rows(updated) == names
    assert "Đã thêm 2 sản phẩm vào bộ sưu tập" in updated.text and "11–12 trong 12 sản phẩm" in updated.text
    table = _product_table(updated, collection=True)
    page_two = {item.key for item in products if item.id in table}
    assert len(page_two) == 2
    removed = taxonomy.post(f"{COLLECTIONS}/{destination}/products/remove?{query}",
                            product_key=[str(item) for item in page_two], confirm="yes")
    assert removed.status_code == 303 and urlsplit(removed.headers["location"]).path == COLLECTIONS
    assert all(_query(removed.headers["location"])[field] == [str(value)] for field, value in filters.items())
    clamped = taxonomy.client.get(removed.headers["location"])
    assert _collection_rows(clamped) == names[::-1]
    assert "1–10 trong 10 sản phẩm" in clamped.text
    assert "Đã gỡ 2 sản phẩm khỏi bộ sưu tập" in clamped.text
    assert collection_members(pr25, destination) == {item.key for item in products} - page_two
    assert collection_members(pr25, source) == {item.key for item in products}


# UC-17 AC-67: Lưu thứ tự Trang chủ giữ trạng thái và xóa bộ không đánh số lại
def test_uc17_ac67_preserves_panel_state_after_home_order_and_frees_deleted_slot(
    pr25, empty_home_collection_slots, taxonomy,
):
    names = [f"{letter} {taxonomy.suffix}" for letter in "ABCDEFGHI"]
    positions = {0: 1, 7: 2, 8: 3}
    keys = [taxonomy.create(name, collection=True, home_order=positions.get(i)) for i, name in enumerate(names)]
    products = [pr25.product() for _ in range(11)]
    selected, removed, third = keys[-1], keys[-2], keys[0]
    assert taxonomy.add(selected, *products, collection=True).status_code == 303
    filters = {
        "q": taxonomy.suffix, "sort": "name_asc", "collection_page": 2, "page": 2,
        "collection_key": str(selected), "product_q": "Sobie Test", "product_status": "active",
    }
    pending = taxonomy.client.get(COLLECTIONS, params=filters)
    assert _collection_rows(pending) == names[-2:]
    assert "11–11 trong 11 sản phẩm" in pending.text
    action = unescape(re.search(r'<form id="collection-home-order"[^>]*action="([^"]+)"', pending.text)[1])
    assert urlsplit(action).path == f"{COLLECTIONS}/home-order"
    assert _query(action) == {name: [str(value)] for name, value in filters.items()}

    saved = taxonomy.post(action, collection_key=[str(key) for key in (selected, removed, third)])
    assert saved.status_code == 303
    location = saved.headers["location"]
    assert urlsplit(location).path == COLLECTIONS
    assert _query(location) == {**_query(action), "saved": ["1"]}
    refreshed = taxonomy.client.get(location)
    assert _collection_rows(refreshed) == names[-2:]
    assert "11–11 trong 11 sản phẩm" in refreshed.text
    workspace = refreshed.text.split('id="collection-list"', 1)[1]
    badge = r'\s*<span class="collection-home-badge"><span[^>]*>⌂</span> Trang chủ #1</span>'
    assert re.search(rf'{re.escape(names[-1])}</span>{badge}', workspace)
    assert re.search(rf'<h2 id="collection-products-heading">{re.escape(names[-1])}</h2>{badge}', workspace)
    assert 'id="collection-home-order-count" aria-live="polite">3/5</span>' in refreshed.text

    deleted = taxonomy.post(f"{COLLECTIONS}/{removed}/delete?{urlencode(filters)}", confirm="yes")
    assert deleted.status_code == 303
    redirected = taxonomy.client.get(deleted.headers["location"])
    assert _collection_rows(redirected) == [names[-1]]
    assert 'id="collection-home-order-count" aria-live="polite">2/5</span>' in redirected.text
    home = pr25.sql("""
        SELECT collection_key, collection_home_order_no FROM catalog.collection
        WHERE collection_home_order_no IS NOT NULL ORDER BY collection_home_order_no
    """)
    assert [tuple(item) for item in home] == [(selected, 1), (third, 3)]
