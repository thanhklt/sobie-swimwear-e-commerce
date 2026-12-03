from pathlib import Path
from uuid import uuid4

from app.config.settings import Config
from app.modules.catalog import service


COLLECTIONS = "/api/v1/catalog/staff/taxonomy/collections"
PNG = b"\x89PNG\r\n\x1a\n" + b"test banner"
JPEG = b"\xff\xd8\xff" + b"replacement banner"


# UC-17 AC-29: Tạo, thay và xóa banner bộ sưu tập
def test_uc17_ac29_collection_banner_create_edit(pr25, monkeypatch, tmp_path):
    monkeypatch.setattr(Config, "CATALOG_DEMO", True)
    monkeypatch.setattr(service, "_BANNER_DIR", tmp_path)
    name = f"Banner {uuid4().hex}"
    client = pr25.client()
    response = client.post(
        COLLECTIONS, headers=pr25.origin, data={"name": name, "banner_description": "Mô tả mùa hè"},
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

        assert client.post(edit_url, headers=pr25.origin, data={"name": name, "remove_banner": "true"}).status_code == 303
        removed = pr25.sql("""
            SELECT collection_banner_image_url, collection_banner_description
            FROM catalog.collection WHERE collection_key = $1
        """, key)[0]
        assert tuple(removed) == (None, None)
        assert not second.exists()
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
