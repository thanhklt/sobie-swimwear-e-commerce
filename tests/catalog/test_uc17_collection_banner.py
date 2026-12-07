from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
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
        page = client.get(COLLECTIONS)
        assert f'src="{image_url}"' in page.text
        assert 'enctype="multipart/form-data"' in page.text
        assert urlsplit(response.headers["location"]).path == f"{COLLECTIONS}/{key}"
        detail = client.get(response.headers["location"])
        assert detail.status_code == 200 and "Thêm bộ sưu tập thành công" in detail.text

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
            edit_url, headers=pr25.origin, data={"name": name, "banner_description": "Mô tả mới"},
        ).status_code == 303
        saved = pr25.sql("""
            SELECT collection_banner_image_url, collection_banner_description
            FROM catalog.collection WHERE collection_key = $1
        """, key)[0]
        assert tuple(saved) == (second_url, "Mô tả mới")
        assert second.read_bytes() == JPEG
        assert 'name="remove_banner"' not in page.text
    finally:
        pr25.sql("DELETE FROM catalog.collection WHERE collection_key = $1", key)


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
    delete = AsyncMock()
    monkeypatch.setattr(cache, "get_redis", lambda: SimpleNamespace(delete=delete))
    client = pr25.client()
    for keys, code, message in [
        (collection_keys, "too_many", "Chỉ chọn tối đa 5 bộ sưu tập"),
        ([collection_keys[0], collection_keys[0]], "duplicate", "Không chọn trùng bộ sưu tập"),
        ([collection_keys[1], uuid4()], "not_found", "Không tìm thấy bộ sưu tập đã chọn"),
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
