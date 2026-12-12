"""Các transaction và trạng thái xác nhận theo UC-33 và UC-34."""

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import AsyncMock

import asyncpg
import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.main import app
from app.modules.catalog import facade
from app.modules.inventory.repository import goods_receipts as receipt_repository


def stock(inventory, variant_key):
    record = inventory.sql("""
        SELECT variant_quantity, variant_cost_price FROM catalog.variant WHERE variant_key = $1
    """, variant_key)[0]
    return tuple(record)


def status(inventory, path):
    return inventory.sql("""
        SELECT goods_receipt_status FROM inventory.goods_receipt WHERE goods_receipt_key::text = $1
    """, path.rsplit("/", 1)[-1])[0][0]


@pytest.mark.parametrize("cache_failure", [False, True])
# UC-34 AC-1: Tính giá vốn bình quân gia quyền
# UC-34 AC-3: Làm tròn ROUND_HALF_UP
def test_uc34_ac1_ac3_postcommit_cache(inventory, monkeypatch, cache_failure, caplog):
    client = inventory.staff_client()
    supplier_key = inventory.supplier(client)
    product = inventory.product(variants=[("M", 250_000, 1)])
    variant_key = product.sizes["M"]
    inventory.sql("UPDATE catalog.variant SET variant_cost_price = 100000 WHERE variant_key = $1", variant_key)
    receipt_path = inventory.receipt(client, supplier_key, variant_key, 1, 100_001)
    observed = []

    async def bump():
        connection = await asyncpg.connect(os.environ["UC01_TEST_DATABASE_URL"])
        try:
            receipt_status = await connection.fetchval(
                "SELECT goods_receipt_status FROM inventory.goods_receipt WHERE goods_receipt_key::text = $1",
                receipt_path.rsplit("/", 1)[-1],
            )
            stock_row = await connection.fetchrow(
                "SELECT variant_quantity, variant_cost_price FROM catalog.variant WHERE variant_key = $1",
                variant_key,
            )
            observed.append((receipt_status, tuple(stock_row)))
        finally:
            await connection.close()
        if cache_failure:
            raise TimeoutError()

    monkeypatch.setattr(facade, "bump_catalog_version", bump)
    result = client.post(receipt_path + "/confirm", data={"confirm": "yes"}, headers=inventory.origin)
    assert result.status_code == 303, result.text
    assert observed == [("CONFIRMED", (2, 100_001))]
    assert ("Catalog cache invalidation failed" in caplog.text) == cache_failure
    assert client.post(
        receipt_path + "/confirm", data={"confirm": "yes"}, headers=inventory.origin,
    ).status_code == 409
    assert len(observed) == 1


def test_uc34_ac6_database_failure_rolls_back_stock_and_draft(inventory, monkeypatch):
    client = inventory.staff_client()
    product = inventory.product(variants=[("M", 250_000, 3)])
    variant_key = product.sizes["M"]
    receipt_path = inventory.receipt(client, inventory.supplier(client), variant_key, 2, 100_000)

    async def fail(*args):
        raise SQLAlchemyError("injected status failure")

    async def unexpected_cache_call():
        pytest.fail("A rolled-back receipt must not invalidate the cache")

    monkeypatch.setattr(receipt_repository, "update_a_goods_receipt_to_confirmed", fail)
    monkeypatch.setattr(facade, "bump_catalog_version", unexpected_cache_call)
    result = client.post(receipt_path + "/confirm", data={"confirm": "yes"}, headers=inventory.origin)
    assert result.status_code == 503
    assert status(inventory, receipt_path) == "DRAFT"
    assert stock(inventory, variant_key) == (3, 0)


@pytest.mark.parametrize("action", ["confirm", "cancel", "edit"])
def test_uc33_ac8_uc34_ac13_concurrent_actions(inventory, monkeypatch, action):
    confirm_client = inventory.staff_client()
    other_client = inventory.staff_client()
    supplier_key = inventory.supplier(confirm_client)
    variant_key = inventory.product(variants=[("M", 250_000, 3)]).sizes["M"]
    receipt_path = inventory.receipt(confirm_client, supplier_key, variant_key, 2, 100_000)
    barrier = Barrier(2, timeout=10)

    async def bump():
        pass

    monkeypatch.setattr(facade, "bump_catalog_version", bump)

    def request(client, endpoint):
        data = {"confirm": "yes"}
        if endpoint == "edit":
            data = {"supplier_key": str(supplier_key), "variant_key": str(variant_key),
                    "quantity": "5", "unit_price": "150000"}
        barrier.wait()
        return client.post(f"{receipt_path}/{endpoint}", data=data, headers=inventory.origin)

    with ThreadPoolExecutor(max_workers=2) as workers:
        confirming = workers.submit(request, confirm_client, "confirm")
        competing = workers.submit(request, other_client, action)
        confirm_code, other_code = confirming.result(20).status_code, competing.result(20).status_code

    if action == "cancel" and other_code == 303:
        assert (confirm_code, status(inventory, receipt_path), stock(inventory, variant_key)) == (409, "CANCELLED", (3, 0))
    elif action == "edit" and other_code == 303:
        assert (confirm_code, status(inventory, receipt_path), stock(inventory, variant_key)) == (303, "CONFIRMED", (8, 93_750))
    else:
        assert sorted((confirm_code, other_code)) == [303, 409]
        assert (status(inventory, receipt_path), stock(inventory, variant_key)) == ("CONFIRMED", (5, 40_000))


def test_uc34_ac16_confirm_and_catalog_edit_share_product_lock(inventory, monkeypatch):
    confirm_client = inventory.staff_client()
    edit_client = inventory.staff_client()
    supplier_key = inventory.supplier(confirm_client)
    product = inventory.product(variants=[("M", 250_000, 0)])
    receipt_path = inventory.receipt(confirm_client, supplier_key, product.sizes["M"], 1, 100_000)
    catalog_path = f"/portal/catalog/products/{product.key}/edit"
    gender = inventory.sql("""
        SELECT product_gender_key FROM catalog.product WHERE product_key = $1
    """, product.key)[0][0]
    data = {"name": "Inventory concurrency edit", "description": "Mô tả mới",
            "gender_key": str(gender), "category_key": str(product.category_key)}
    barrier = Barrier(2, timeout=10)

    async def bump():
        pass

    monkeypatch.setattr(facade, "bump_catalog_version", bump)

    def edit():
        barrier.wait()
        return edit_client.post(catalog_path, data=data, headers=inventory.origin).status_code

    def confirm():
        barrier.wait()
        return confirm_client.post(
            receipt_path + "/confirm", data={"confirm": "yes"}, headers=inventory.origin,
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        editing = workers.submit(edit)
        confirming = workers.submit(confirm)
        edit_code = editing.result(20)
        assert confirming.result(20) == 303
    assert edit_code in (303, 409)
    expected_name = data["name"] if edit_code == 303 else f"Sobie Test {product.id}"
    saved_name = inventory.sql("SELECT product_name FROM catalog.product WHERE product_key = $1", product.key)[0][0]
    assert saved_name == expected_name
    assert status(inventory, receipt_path) == "CONFIRMED"
    assert edit_client.post(
        catalog_path, data=data | {"name": "Đổi tên sau xác nhận"}, headers=inventory.origin,
    ).status_code == 409
    assert edit_client.post(
        catalog_path, data=data | {"name": saved_name, "description": "Chỉ sửa mô tả"}, headers=inventory.origin,
    ).status_code == 303


# UC-14 AC-6b: Cho đổi trạng thái sản phẩm sau khi đã xác nhận nhập kho.
def test_uc14_ac6b_staff_can_toggle_product_after_confirming_receipt(inventory, monkeypatch):
    monkeypatch.setattr(facade, "bump_catalog_version", AsyncMock())
    staff = inventory.staff_client()
    product = inventory.product(variants=[("M", 250_000, 0), ("L", 280_000, 0)])
    variant_key = product.sizes["M"]
    receipt = inventory.receipt(staff, inventory.supplier(staff), variant_key, 2, 90_000)
    assert staff.post(receipt + "/confirm", headers=inventory.origin, data={"confirm": "yes"}).status_code == 303
    product_path = f"/portal/catalog/products/{product.key}"
    editor = staff.get(product_path + "/edit")
    assert editor.status_code == 200
    assert '<button class="button-secondary">Cập nhật trạng thái</button>' in editor.text

    for target in ("INACTIVE", "ACTIVE"):
        response = staff.post(product_path + "/status", headers=inventory.origin, data={"status": target})
        assert response.status_code == 303, response.text
        assert inventory.sql(
            "SELECT product_status FROM catalog.product WHERE product_key = $1", product.key,
        )[0][0] == target
        assert stock(inventory, variant_key) == (2, 90_000)
        assert status(inventory, receipt) == "CONFIRMED"


# UC-34 AC-18 / UC-16 AC-17: Nhập kho và định giá bán ghi các trường riêng.
@pytest.mark.parametrize("product_status", ["ACTIVE", "INACTIVE"])
def test_uc34_ac18_uc16_ac17_prices_are_independent_of_receipt(inventory, monkeypatch, product_status):
    monkeypatch.setattr(facade, "bump_catalog_version", AsyncMock())
    staff = inventory.staff_client()
    product = inventory.product(status=product_status, variants=(("M", 250_000, 0), ("L", None, 0)))
    variant_key = product.sizes["M"]
    sizes = [str(row[0]) for row in inventory.sql("""
        SELECT variant_size_key FROM catalog.variant WHERE variant_product_key = $1 ORDER BY variant_sell_price NULLS LAST
    """, product.key)]
    path = f"/portal/catalog/products/{product.key}"
    assert staff.get(path + "/edit").status_code == 200  # Mở bảng giá trước khi xác nhận nhập.
    receipt = inventory.receipt(staff, inventory.supplier(staff), variant_key, 2, 90_000)
    assert staff.post(receipt + "/confirm", headers=inventory.origin, data={"confirm": "yes"}).status_code == 303
    assert inventory.sql("SELECT variant_sell_price FROM catalog.variant WHERE variant_key = $1", variant_key)[0][0] == 250_000

    response = staff.post(path + "/variants", headers=inventory.origin, data={
        f"sell_price_{sizes[0]}": "275000", f"sell_price_{sizes[1]}": "280000",
    })
    assert response.status_code == 303, response.text
    assert 'value="275000"' in staff.get(response.headers["location"]).text
    assert status(inventory, receipt) == "CONFIRMED"
    assert stock(inventory, variant_key) == (2, 90_000)
    assert inventory.sql("""
        SELECT goods_receipt_detail_unit_price FROM inventory.goods_receipt_detail
        WHERE goods_receipt_detail_variant_key = $1
    """, variant_key)[0][0] == 90_000
    assert inventory.sql(
        "SELECT variant_sell_price FROM catalog.variant WHERE variant_key = $1", product.sizes["L"],
    )[0][0] == 280_000
    assert inventory.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == product_status


# UC-34 AC-18: Hai lần ghi đồng thời lưu đúng giá bán, tồn kho và giá vốn.
def test_uc34_ac18_concurrent_confirm_receipt_and_sell_price(inventory, monkeypatch):
    monkeypatch.setattr(facade, "bump_catalog_version", AsyncMock())
    receipt_client, pricing_client = inventory.staff_client(), inventory.staff_client()
    product = inventory.product(variants=(("M", 250_000, 0),))
    variant_key = product.sizes["M"]
    size_key = inventory.sql("SELECT variant_size_key FROM catalog.variant WHERE variant_key = $1", variant_key)[0][0]
    receipt = inventory.receipt(receipt_client, inventory.supplier(receipt_client), variant_key, 2, 90_000)
    receipt_token = receipt_client.cookies.get("portal_session")
    pricing_token = pricing_client.cookies.get("portal_session")

    async def submit_both():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://testserver") as client:
            return await asyncio.wait_for(asyncio.gather(
                client.post(receipt + "/confirm", data={"confirm": "yes"}, headers=inventory.origin | {
                    "Cookie": f"portal_session={receipt_token}",
                }),
                client.post(f"/portal/catalog/products/{product.key}/variants", data={
                    f"sell_price_{size_key}": "275000",
                }, headers=inventory.origin | {"Cookie": f"portal_session={pricing_token}"}),
            ), timeout=15)

    receipt_response, price_response = asyncio.run(submit_both())

    assert receipt_response.status_code == price_response.status_code == 303, (receipt_response.text, price_response.text)
    assert status(inventory, receipt) == "CONFIRMED"
    assert stock(inventory, variant_key) == (2, 90_000)
    assert inventory.sql("SELECT variant_sell_price FROM catalog.variant WHERE variant_key = $1", variant_key)[0][0] == 275_000


# UC-14 AC-35: Form mở trước khi nhập kho không vượt được khóa Gallery.
def test_uc14_ac35_confirmed_receipt_blocks_stale_gallery_upload(inventory, monkeypatch):
    from io import BytesIO

    from PIL import Image

    from app.modules.catalog import gallery_storage

    monkeypatch.setattr(facade, "bump_catalog_version", AsyncMock())
    storage = AsyncMock()
    monkeypatch.setattr(gallery_storage, "upload_images", storage)
    client = inventory.staff_client()
    original = "https://legacy.test/cover.jpg"
    product = inventory.product(variants=(("M", 250_000, 0),), images=((1, original),))
    path = f"/portal/catalog/products/{product.key}"
    assert client.get(path + "/edit").status_code == 200
    receipt = inventory.receipt(client, inventory.supplier(client), product.sizes["M"], 1, 90_000)
    assert client.post(receipt + "/confirm", headers=inventory.origin, data={"confirm": "yes"}).status_code == 303
    image = BytesIO()
    Image.new("RGB", (2, 2)).save(image, format="PNG")
    response = client.post(
        path + "/gallery", headers=inventory.origin,
        files={"gallery_image": ("new.png", image.getvalue(), "image/png")},
    )
    assert response.status_code == 409
    storage.assert_not_awaited()
    assert inventory.sql("SELECT gallery_url FROM catalog.gallery WHERE gallery_product_key = $1", product.key)[0][0] == original
