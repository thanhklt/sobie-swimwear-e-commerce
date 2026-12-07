import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select

from app.config.settings import Config
from app.main import app
from app.modules.catalog import cache, models, service


COLLECTIONS = "/api/v1/catalog/staff/taxonomy/collections"
HOME_ORDER = f"{COLLECTIONS}/home-order"
PNG = b"\x89PNG\r\n\x1a\n" + b"test banner"
JPEG = b"\xff\xd8\xff" + b"replacement banner"


# UC-17 AC-3: Chuẩn hóa khoảng trắng đầu/cuối và gom khoảng trắng nội bộ
# UC-17 AC-5: Thêm bộ sưu tập thành công
# UC-17 AC-29: Tạo, thay và giữ ảnh banner bộ sưu tập
def test_uc17_ac3_ac5_ac29_collection_banner_create_edit(pr25, monkeypatch, tmp_path):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    suffix = uuid4().hex
    name = f"Banner {suffix}"
    client = pr25.client()
    response = client.post(
        COLLECTIONS, headers=pr25.origin,
        data={"name": f"  Banner   {suffix}  ", "banner_description": "Mô tả mùa hè"},
        files={"banner_image": ("banner.html", PNG, "text/html")},
    )
    assert response.status_code == 303
    key, image_url, description = pr25.sql("""
        SELECT collection_key, collection_banner_image_url, collection_banner_description
        FROM catalog.collection WHERE collection_name = $1
    """, name)[0]
    try:
        first = tmp_path / Path(image_url).name
        assert first.suffix == ".png" and first.read_bytes() == PNG
        assert description == "Mô tả mùa hè"
        destination = urlsplit(response.headers["location"])
        assert destination.path == COLLECTIONS
        assert parse_qs(destination.query)["collection_key"] == [str(key)]
        page = client.get(response.headers["location"])
        assert page.status_code == 200 and "Thêm bộ sưu tập thành công" in page.text
        assert page.context["selected_item"]["key"] == key
        assert f'src="{image_url}"' in page.text
        assert 'enctype="multipart/form-data"' in page.text
        dialog = re.search(r'<dialog id="collection-edit"[^>]*>(.*?)</dialog>', page.text, re.S)[1]
        assert 'enctype="multipart/form-data"' in dialog and 'maxlength="300"' in dialog

        edit_url = f"{COLLECTIONS}/{key}/edit"
        for invalid in (b"not an image", JPEG + b"x" * (5 * 1024 * 1024)):
            rejected = client.post(edit_url, headers=pr25.origin, data={"name": name},
                                   files={"banner_image": ("test.jpg", invalid, "image/jpeg")})
            assert rejected.status_code == 400
            assert first.is_file()

        assert client.post(
            edit_url, headers=pr25.origin, data={"name": name},
            files={"banner_image": ("replacement", JPEG, "application/octet-stream")},
        ).status_code == 303
        second_url = pr25.sql("SELECT collection_banner_image_url FROM catalog.collection WHERE collection_key = $1",
                              key)[0][0]
        second = tmp_path / Path(second_url).name
        assert not first.exists() and second.read_bytes() == JPEG

        assert client.post(
            edit_url, headers=pr25.origin, data={"name": name, "banner_description": "Mô tả mới\nDòng thứ hai"},
        ).status_code == 303
        saved = pr25.sql("""
            SELECT collection_banner_image_url, collection_banner_description
            FROM catalog.collection WHERE collection_key = $1
        """, key)[0]
        assert tuple(saved) == (second_url, "Mô tả mới\nDòng thứ hai")
        edited = client.get(COLLECTIONS, params={"collection_key": key})
        assert '>Mô tả mới\nDòng thứ hai</textarea>' in edited.text
        assert second.read_bytes() == JPEG
        assert 'name="remove_banner"' not in page.text
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_key = $1", key)


# UC-17 AC-17: Xóa mục chưa được sử dụng
# UC-17 AC-29: Tạo, thay và giữ ảnh banner bộ sưu tập
def test_uc17_ac17_ac29_deletes_empty_collection_and_keeps_shared_banner_until_last_reference(
    pr25, monkeypatch, tmp_path,
):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    banner = tmp_path / f"{uuid4()}.png"
    banner.write_bytes(PNG)
    image = f"/static/images/collections/{banner.name}"
    suffix = uuid4().hex
    names = [f"{label} {suffix}" for label in ("Thu", "Đông")]
    keys = [pr25.sql("""
        INSERT INTO catalog.collection (collection_name, collection_banner_image_url)
        VALUES ($1, $2) RETURNING collection_key
    """, name, image)[0][0] for name in names]
    try:
        client = pr25.client()
        for index, key in enumerate(keys):
            response = client.post(
                f"{COLLECTIONS}/{key}/delete?q={suffix}", headers=pr25.origin, data={"confirm": "yes"},
            )
            assert response.status_code == 303
            assert not pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_key = $1", key)
            updated = client.get(response.headers["location"])
            assert updated.status_code == 200 and "Đã xóa bộ sưu tập" in updated.text
            assert names[index] not in updated.text
            if index == 0:
                assert names[1] in updated.text
                assert banner.read_bytes() == PNG
            else:
                assert not banner.exists()
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_key = ANY($1::uuid[])", keys)


# UC-17 AC-30: Đổi tên bộ sưu tập đang được sử dụng
def test_uc17_ac30_rename_collection_without_constraint(pr25, catalog_product, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    old = f"Mùa hè {uuid4().hex}"
    product = catalog_product("Áo bơi", "Bikini", "Nữ", collections=(old,))
    key = pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_name = $1", old)[0][0]
    new = f"{old} mới"
    response = pr25.client().post(f"{COLLECTIONS}/{key}/edit", data={"name": new}, headers=pr25.origin)
    assert response.status_code == 303
    assert tuple(pr25.sql("""
        SELECT c.collection_name, pc.product_collection_product_key
        FROM catalog.collection c JOIN catalog.product_collection pc
          ON pc.product_collection_collection_key = c.collection_key
        WHERE c.collection_key = $1
    """, key)[0]) == (new, product.key)


# UC-17 AC-31: Chặn thêm bộ sưu tập thiếu ảnh banner
def test_uc17_ac31_creation_requires_banner_and_keeps_name(monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    catalog = SimpleNamespace(
        create_taxonomy=AsyncMock(),
        get_taxonomy_page=AsyncMock(return_value={"kind": "collections", "items": [], "home_collections": [], "q": ""}),
    )
    monkeypatch.setitem(app.state._state, "catalog", catalog)
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as client:
        response = client.post(
            COLLECTIONS, headers={"Origin": "https://testserver"}, data={"name": "Bộ sưu tập mới"},
        )
    assert response.status_code == 400
    assert 'value="Bộ sưu tập mới"' in response.text
    assert 'aria-describedby="taxonomy-create-image-error"' in response.text
    assert 'id="taxonomy-create-image-error" role="alert">Vui lòng chọn ảnh banner' in response.text
    catalog.create_taxonomy.assert_not_awaited()


# UC-17 AC-54: Popup Bộ sưu tập có banner và các bộ lọc sản phẩm
def test_uc17_ac54_collection_creation_popup(pr25, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    products = [pr25.product(status=status) for status in ("ACTIVE", "INACTIVE")]
    response = pr25.client().get(COLLECTIONS)
    assert response.status_code == 200
    assert re.search(r'<button\b[^>]*data-category-create-open[^>]*>\+ Thêm bộ sưu tập</button>', response.text)
    assert 'collection-create-dialog' in response.text
    assert 'class="collection-banner-upload"' in response.text
    assert 'data-banner-upload' in response.text
    assert 'enctype="multipart/form-data"' in response.text
    assert '<option value="none">Chưa thuộc danh mục nào</option>' in response.text
    assert '<option value="none">Chưa thuộc bộ sưu tập nào</option>' in response.text
    assert all(f'aria-label="Chọn {product.id}"' in response.text for product in products)


# UC-17 AC-55: Tạo bộ sưu tập cùng sản phẩm, hoặc bộ rỗng
@pytest.mark.parametrize("with_products", [False, True])
def test_uc17_ac55_creates_collection_with_products(pr25, monkeypatch, tmp_path, with_products):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    first, second = pr25.product(), pr25.product(status="INACTIVE")
    name = f"Popup collection {uuid4().hex}"
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    previous = pr25.sql("SELECT product_category_product_key, product_category_category_key FROM catalog.product_category WHERE product_category_product_key = ANY($1::uuid[]) ORDER BY product_category_product_key", [first.key, second.key])
    try:
        response = pr25.client().post(
            COLLECTIONS, headers=pr25.origin,
            data={"name": name, "banner_description": "Bộ sưu tập mới", "product_key": [str(first.key), str(second.key), str(first.key)] if with_products else []},
            files={"banner_image": ("banner.png", PNG, "image/png")},
        )
        assert response.status_code == 303
        key, image, description, home_order = pr25.sql("SELECT collection_key, collection_banner_image_url, collection_banner_description, collection_home_order_no FROM catalog.collection WHERE collection_name = $1", name)[0]
        destination = urlsplit(response.headers["location"])
        assert destination.path == COLLECTIONS and parse_qs(destination.query)["collection_key"] == [str(key)]
        members = {row[0] for row in pr25.sql("SELECT product_collection_product_key FROM catalog.product_collection WHERE product_collection_collection_key = $1", key)}
        assert members == ({first.key, second.key} if with_products else set())
        assert (tmp_path / Path(image).name).read_bytes() == PNG
        assert description == "Bộ sưu tập mới" and home_order is None
        current = pr25.sql("SELECT product_category_product_key, product_category_category_key FROM catalog.product_category WHERE product_category_product_key = ANY($1::uuid[]) ORDER BY product_category_product_key", [first.key, second.key])
        assert current == previous
        delete.assert_awaited_once_with(cache.TAXA, cache.PRODUCTS)
    finally:
        pr25.sql("DELETE FROM catalog.product_collection WHERE product_collection_collection_key IN (SELECT collection_key FROM catalog.collection WHERE collection_name = $1)", name)
        pr25.sql("DELETE FROM catalog.collection WHERE collection_name = $1", name)


# UC-17 AC-56: Lỗi liên kết rollback bộ sưu tập và dọn banner mới
@pytest.mark.parametrize("missing_product", [False, True])
def test_uc17_ac56_rolls_back_collection_and_banner(pr25, monkeypatch, tmp_path, missing_product):
    from app.modules.catalog.repository import CatalogRepository

    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    product = pr25.product()
    name = f"Rollback collection {uuid4().hex}"
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    if not missing_product:
        original = CatalogRepository.add_taxonomy_products

        async def fail_after_insert(repo, db, kind, key, keys):
            await original(repo, db, kind, key, keys)
            raise SQLAlchemyError("Simulated membership write failure")

        monkeypatch.setattr(CatalogRepository, "add_taxonomy_products", fail_after_insert)
    response = pr25.client().post(
        COLLECTIONS, headers=pr25.origin,
        data={"name": name, "banner_description": "Mô tả giữ lại", "product_key": [str(product.key), str(uuid4())] if missing_product else [str(product.key)]},
        files={"banner_image": ("banner.png", PNG, "image/png")},
    )
    assert response.status_code == (404 if missing_product else 503)
    assert not pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_name = $1", name)
    assert not list(tmp_path.iterdir())
    assert 'data-reopen="true"' in response.text
    assert '>Mô tả giữ lại</textarea>' in response.text
    assert f'value="{product.key}" aria-label="Chọn {product.id}" checked' in response.text
    delete.assert_not_awaited()


# UC-17 AC-56: Lỗi tên/ảnh giữ dữ liệu popup, không lưu tệp mới
@pytest.mark.parametrize("invalid", ["missing_banner", "invalid_banner", "duplicate_name"])
def test_uc17_ac56_collection_errors_keep_selection(pr25, monkeypatch, tmp_path, invalid):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    product = pr25.product()
    name = f"Collection error {uuid4().hex}"
    existing = None
    if invalid == "duplicate_name":
        existing = pr25.sql("INSERT INTO catalog.collection (collection_name, collection_banner_image_url) VALUES ($1, '/static/images/collections/demo.jpg') RETURNING collection_key", name)[0][0]
    try:
        files = {} if invalid == "missing_banner" else {"banner_image": ("banner.png", b"invalid image" if invalid == "invalid_banner" else PNG, "image/png")}
        response = pr25.client().post(COLLECTIONS, headers=pr25.origin, data={"name": name, "banner_description": "Giữ mô tả", "product_key": [str(product.key)]}, files=files)
        assert response.status_code == (409 if invalid == "duplicate_name" else 400)
        assert 'data-reopen="true"' in response.text
        assert f'value="{name}"' in response.text and '>Giữ mô tả</textarea>' in response.text
        assert f'value="{product.key}" aria-label="Chọn {product.id}" checked' in response.text
        assert not list(tmp_path.iterdir())
        assert pr25.sql("SELECT count(*) FROM catalog.collection WHERE collection_name = $1", name)[0][0] == (1 if existing else 0)
    finally:
        if existing:
            pr25.sql("DELETE FROM catalog.collection WHERE collection_key = $1", existing)


@pytest.fixture
def collection_keys(pr25, empty_home_collection_slots, monkeypatch):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    keys = []
    try:
        for index in range(6):
            key = pr25.sql("""
                INSERT INTO catalog.collection (
                    collection_name, collection_banner_image_url, collection_home_order_no
                ) VALUES ($1, $2, $3) RETURNING collection_key
            """, f"Bộ sưu tập {uuid4().hex}", "/static/images/collections/he-2026.jpg",
                index + 1 if index < 5 else None)[0][0]
            keys.append(key)
        yield keys
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_key = ANY($1::uuid[])", keys)


def saved_home_keys(pr25):
    return [row[0] for row in pr25.sql("""
        SELECT collection_key FROM catalog.collection WHERE collection_home_order_no IS NOT NULL
        ORDER BY collection_home_order_no
    """)]


def submit_home_order(pr25, keys):
    return pr25.client().post(HOME_ORDER, headers=pr25.origin, data={"collection_key": [str(key) for key in keys]})


# UC-17 AC-32: Lưu danh sách và thứ tự bộ sưu tập trên trang chủ
def test_uc17_ac32_home_order_commits_before_taxa_invalidation(pr25, collection_keys, monkeypatch):
    collection = models.Collection
    new_order = [collection_keys[1], collection_keys[0], collection_keys[5]]
    expected = [(key, position) for position, key in enumerate(new_order, 1)]

    async def delete_after_commit(*keys):
        assert keys == (cache.TAXA, cache.PRODUCTS)
        async with pr25.sessions() as db:
            rows = await db.exec(
                select(collection.collection_key, collection.collection_home_order_no)
                .where(collection.collection_home_order_no.is_not(None))
                .order_by(collection.collection_home_order_no)
            )
            assert [tuple(row) for row in rows] == expected

    delete = AsyncMock(side_effect=delete_after_commit)
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    response = submit_home_order(pr25, new_order)
    assert response.status_code == 303 and response.headers["location"] == f"{COLLECTIONS}?saved=1"
    assert saved_home_keys(pr25) == new_order
    delete.assert_awaited_once_with(cache.TAXA, cache.PRODUCTS)

    expected.clear()
    response = submit_home_order(pr25, [])
    assert response.status_code == 303 and response.headers["location"] == f"{COLLECTIONS}?saved=1"
    assert saved_home_keys(pr25) == []
    assert delete.await_count == 2


# UC-17 AC-33: Từ chối danh sách trang chủ không hợp lệ
def test_uc17_ac33_rejects_invalid_home_order_without_writing(pr25, collection_keys, monkeypatch):
    deleted = collection_keys[-1]
    response = pr25.client().post(f"{COLLECTIONS}/{deleted}/delete", headers=pr25.origin, data={"confirm": "yes"})
    assert response.status_code == 303
    assert not pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_key = $1", deleted)
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    client = pr25.client()
    for keys, code, message in [
        (collection_keys, "too_many", "Chỉ chọn tối đa 5 bộ sưu tập"),
        ([collection_keys[0], collection_keys[0]], "duplicate", "Không chọn trùng bộ sưu tập"),
        ([collection_keys[1], deleted], "not_found", "Không tìm thấy bộ sưu tập đã chọn"),
    ]:
        response = submit_home_order(pr25, keys)
        location = urlsplit(response.headers["location"])
        assert response.status_code == 303 and location.path == COLLECTIONS
        assert parse_qs(location.query) == {"home_order_error": [code]}
        assert message in client.get(response.headers["location"]).text
        assert saved_home_keys(pr25) == collection_keys[:5]
    delete.assert_not_awaited()


# UC-17 AC-34: Hoán đổi bộ sưu tập khi đủ 5
def test_uc17_ac34_saves_replacement_in_the_same_home_position(pr25, collection_keys):
    new_order = [*collection_keys[:2], collection_keys[5], *collection_keys[3:5]]
    response = submit_home_order(pr25, new_order)
    assert response.status_code == 303 and response.headers["location"] == f"{COLLECTIONS}?saved=1"
    assert saved_home_keys(pr25) == new_order
    page = pr25.client().get(COLLECTIONS)
    _, other_list = page.text.split('<ul id="collection-other-list"', 1)
    assert f'data-collection="{collection_keys[2]}"' in other_list.split("</ul>", 1)[0]


# UC-17 AC-66: Giữ bộ hợp lệ và cập nhật hai khung sau khi ghi
@pytest.mark.parametrize("conflicting", [False, True])
def test_uc17_ac66_opens_new_collection_on_its_left_page(pr25, monkeypatch, tmp_path, conflicting):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    suffix = uuid4().hex
    names = [f"{letter} {suffix}" for letter in "ABCDEFGH"]
    name = f"ZZ {uuid4().hex if conflicting else suffix}"
    try:
        keys = [pr25.sql("""
            INSERT INTO catalog.collection (collection_name, collection_banner_image_url)
            VALUES ($1, '/static/images/collections/he-2026.jpg') RETURNING collection_key
        """, item)[0][0] for item in names]
        filters = {
            "q": suffix, "availability": "with_products" if conflicting else "empty",
            "home": "shown" if conflicting else "hidden", "sort": "name_asc",
            "collection_key": keys[0], "product_q": "SP-0001", "product_status": "inactive", "page": 3,
        }
        client = pr25.client()
        response = client.post(
            f"{COLLECTIONS}?{urlencode(filters)}", headers=pr25.origin, data={"name": name},
            files={"banner_image": ("banner.png", PNG, "image/png")},
        )
        assert response.status_code == 303
        key = pr25.sql("SELECT collection_key FROM catalog.collection WHERE collection_name = $1", name)[0][0]
        location = response.headers["location"]
        destination = urlsplit(location)
        assert destination.path == COLLECTIONS
        query = parse_qs(destination.query)
        assert query["collection_key"] == [str(key)]
        for field in ("sort", "product_q", "product_status"):
            assert query[field] == [filters[field]]
        assert query.get("page", ["1"]) == ["1"]
        if conflicting:
            assert "q" not in query
            assert query.get("home", ["all"]) == ["all"]
            assert query.get("availability", ["all"]) == ["all"]
        else:
            assert query["collection_page"] == ["2"]
            for field in ("q", "availability", "home"):
                assert query[field] == [filters[field]]
        page = client.get(location)
        assert page.status_code == 200
        assert page.context["selected_item"]["key"] == key
        assert f'<span class="collection-row-name">{name}</span>' in page.text
        assert page.context["collection_page"] == int(query.get("collection_page", ["1"])[0])
        assert "Bộ sưu tập chưa có sản phẩm" in page.text
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_name = ANY($1::text[])", [*names, name])
