"""Các transaction và trạng thái xác nhận theo UC-33 và UC-34."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import asyncpg
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.modules.catalog import facade
from app.modules.inventory import repository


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
    product = inventory.product(variants=[("M", 250_000, 1, "ACTIVE")])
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
    product = inventory.product(variants=[("M", 250_000, 3, "ACTIVE")])
    variant_key = product.sizes["M"]
    receipt_path = inventory.receipt(client, inventory.supplier(client), variant_key, 2, 100_000)

    async def fail(*args):
        raise SQLAlchemyError("injected status failure")

    async def unexpected_cache_call():
        pytest.fail("A rolled-back receipt must not invalidate the cache")

    monkeypatch.setattr(repository, "set_receipt_status", fail)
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
    variant_key = inventory.product(variants=[("M", 250_000, 3, "ACTIVE")]).sizes["M"]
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
    product = inventory.product(variants=[("M", 250_000, 0, "ACTIVE")])
    receipt_path = inventory.receipt(confirm_client, supplier_key, product.sizes["M"], 1, 100_000)
    catalog_path = f"/api/v1/catalog/staff/products/{product.key}/edit"
    category, gender = inventory.sql("""
        SELECT product_category_key, product_gender_key FROM catalog.product WHERE product_key = $1
    """, product.key)[0]
    data = {"name": "Inventory concurrency edit", "description": "Mô tả mới",
            "category_key": str(category), "gender_key": str(gender)}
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
