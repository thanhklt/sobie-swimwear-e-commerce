
import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import asyncpg
import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.main import app
from app.modules.catalog import cache
from app.modules.catalog.repository import CatalogRepository


PRODUCTS = "/api/v1/catalog/staff/products"


def price_payload(pr25, entries):
    sizes = {row["size_name"]: str(row["size_key"]) for row in pr25.sql("SELECT size_name, size_key FROM catalog.size")}
    return {f"sell_price_{sizes[size]}": price for size, price in entries}


def price_rows(pr25, product):
    return {
        row["size_name"]: row["variant_sell_price"]
        for row in pr25.sql("""
            SELECT size_name, variant_sell_price FROM catalog.variant
            JOIN catalog.size ON size_key = variant_size_key WHERE variant_product_key = $1
        """, product.key)
    }


# UC-16 AC-1: Đặt giá cho biến thể chưa có giá
# UC-16 AC-3: Đặt giá cho biến thể của size được chọn trong transaction
# UC-16 AC-11: Lưu một size có giá và giữ nguyên size chưa định giá
def test_uc16_ac1_ac3_ac11_set_initial_prices(pr25):
    product = pr25.product(status="INACTIVE", variants=(("S", None, 5), ("M", None, 5), ("L", None, 5)))
    staff = pr25.staff_client()
    path = f"{PRODUCTS}/{product.key}"
    response = staff.post(path + "/variants", headers=pr25.origin, data=price_payload(
        pr25, [("S", "300000"), ("M", "320000"), ("L", "")],
    ))
    assert response.status_code == 303, response.text
    page = staff.get(response.headers["location"])
    assert 'value="300000"' in page.text and 'value="320000"' in page.text
    assert price_rows(pr25, product) == {"S": 300_000, "M": 320_000, "L": None}
    assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "INACTIVE"

    response = staff.post(path + "/variants", headers=pr25.origin, data=price_payload(pr25, [("M", "330000")]))
    assert response.status_code == 303, response.text
    assert price_rows(pr25, product) == {"S": 300_000, "M": 330_000, "L": None}
    assert staff.post(path + "/status", headers=pr25.origin, data={"status": "ACTIVE"}).status_code == 303
    assert pr25.page_data(pr25.client().get(product.url))


@pytest.mark.parametrize(("invalid", "message"), [
    ("0", "Giá bán phải là số nguyên lớn hơn 0"),
    ("-50000", "Giá bán phải là số nguyên lớn hơn 0"),
    ("300000.5", "Giá bán phải là số nguyên lớn hơn 0"),
    ("abc", "Giá bán phải là số nguyên lớn hơn 0"),
    ("1000000000000", "Giá vượt giới hạn cho phép"),
    ("", "Giá bán không được để trống"),
])
# UC-16 AC-4: Giá không hợp lệ (nhỏ hơn hoặc bằng 0, số thập phân, chuỗi ký tự, vượt giới hạn lưu trữ)
# UC-16 AC-5: Chặn xóa trắng giá của size đã có giá
# UC-16 AC-12: Lưu theo lô all-or-nothing khi có một size bị lỗi validation
def test_uc16_ac4_ac5_ac12_reports_error_for_submitted_size(pr25, monkeypatch, invalid, message):
    product = pr25.product(variants=(("S", 300_000, 2), ("M", 320_000, 2)))
    data = price_payload(pr25, [("S", "350000"), ("M", invalid)])
    size_s, size_m = (field.removeprefix("sell_price_") for field in data)
    invalidate = AsyncMock()
    monkeypatch.setattr(cache, "invalidate", invalidate)

    failed = pr25.staff_client().post(f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin, data=data)

    assert failed.status_code == 400
    assert f'aria-describedby="variant-price-error-{size_m}"' in failed.text
    assert f'aria-describedby="variant-price-error-{size_s}"' not in failed.text
    assert message in failed.text and 'value="350000"' in failed.text
    assert price_rows(pr25, product) == {"S": 300_000, "M": 320_000}
    invalidate.assert_not_awaited()


# UC-16 AC-12: Lưu theo lô all-or-nothing khi có một size bị lỗi validation
def test_uc16_ac12_ignores_price_for_unselected_size_without_variant(pr25):
    product = pr25.product(variants=(("S", 300_000, 2),))
    other = pr25.product(variants=(("L", 355_000, 3),))
    response = pr25.staff_client().post(
        f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
        data=price_payload(pr25, [("S", "350000"), ("L", "360000")]),
    )

    assert response.status_code == 303, response.text
    assert price_rows(pr25, product) == {"S": 350_000}
    assert price_rows(pr25, other) == {"L": 355_000}


@pytest.mark.parametrize("role", ["admin", "customer"])
# UC-16 AC-9: Phân quyền truy cập (RBAC)
def test_uc16_ac9_price_endpoint_requires_employee(pr25, monkeypatch, role):
    from app.modules.identity.facade import Role
    from app.security import session

    actor = SimpleNamespace(role=Role(role))
    monkeypatch.setattr(session, "authenticate_session", AsyncMock(return_value=actor))
    product = pr25.product(variants=(("S", 300_000, 2),))
    client = pr25.client()
    client.cookies.set("portal_session", "non-employee-session")
    url = f"{PRODUCTS}/{product.key}"
    assert client.get(url + "/edit").status_code == 403
    assert client.post(url + "/variants", headers=pr25.origin, data=price_payload(
        pr25, [("S", "350000")],
    )).status_code == 403
    assert price_rows(pr25, product) == {"S": 300_000}


# UC-16 AC-13: Rollback toàn bộ khi lỗi ghi database giữa chừng
def test_uc16_ac13_rolls_back_price_batch(pr25, monkeypatch):
    product = pr25.product(variants=(("S", 300_000, 2), ("M", 320_000, 2)))
    update = CatalogRepository.update_variant_prices

    async def fail_after_first(repo, db, prices):
        key, price = next(iter(prices.items()))
        await update(repo, db, {key: price})
        raise SQLAlchemyError("Price update failed")

    invalidate = AsyncMock()
    monkeypatch.setattr(CatalogRepository, "update_variant_prices", fail_after_first)
    monkeypatch.setattr(cache, "invalidate", invalidate)
    response = pr25.staff_client().post(
        f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
        data=price_payload(pr25, [("S", "350000"), ("M", "360000")]),
    )

    assert response.status_code == 503
    assert price_rows(pr25, product) == {"S": 300_000, "M": 320_000}
    invalidate.assert_not_awaited()


@pytest.mark.parametrize("redis_fails", [False, True])
# UC-16 AC-6: Đổi giá sản phẩm đang bán (ACTIVE) khi Redis hoạt động bình thường
# UC-16 AC-15: Đổi giá thành công nhưng lỗi làm mới cache Redis (E5)
def test_uc16_ac6_ac15_invalidates_after_commit(pr25, monkeypatch, caplog, redis_fails):
    product = pr25.product(variants=(("M", 300_000, 5),))
    variant_key = product.sizes["M"]

    async def delete(key):
        conn = await asyncpg.connect(os.environ["UC01_TEST_DATABASE_URL"])
        try:
            assert await conn.fetchval(
                "SELECT variant_sell_price FROM catalog.variant WHERE variant_key = $1", variant_key,
            ) == 350_000
        finally:
            await conn.close()
        if redis_fails:
            raise TimeoutError("Redis unavailable")

    redis = SimpleNamespace(delete=AsyncMock(side_effect=delete), get=AsyncMock(return_value=None), set=AsyncMock())
    monkeypatch.setattr(cache, "get_redis", lambda: redis)
    response = pr25.staff_client().post(
        f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
        data=price_payload(pr25, [("M", "350000")]),
    )

    assert response.status_code == 303, response.text
    redis.delete.assert_awaited_once_with(cache.PRODUCTS)
    assert ("Redis DEL catalog:products failed" in caplog.text) is redis_fails
    assert price_rows(pr25, product) == {"M": 350_000}
    assert pr25.sql("SELECT product_status FROM catalog.product WHERE product_key = $1", product.key)[0][0] == "ACTIVE"
    assert "350000" in pr25.client().get(product.url).text


# UC-16 AC-16: Kiểm soát tương tranh khi đổi giá và tạo biến thể mới diễn ra đồng thời (Shared Parent Product Lock)
def test_uc16_ac16_price_and_variant_creation_share_product_lock(pr25):
    product = pr25.product(status="INACTIVE", variants=(("M", 320_000, 2),))
    url = f"{PRODUCTS}/{product.key}"
    prices = price_payload(pr25, [("M", "350000")])
    new_variant = price_payload(pr25, [("L", "280000")])
    new_variant["size_key"] = next(iter(new_variant)).removeprefix("sell_price_")
    tokens = [pr25.staff_client().cookies.get("portal_session") for _ in range(2)]

    async def submit_both():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://testserver") as client:
            return await asyncio.wait_for(asyncio.gather(
                client.post(url + "/variants", data=prices, headers=pr25.origin | {
                    "Cookie": f"portal_session={tokens[0]}",
                }),
                client.post(url + "/variants", data=new_variant, headers=pr25.origin | {
                    "Cookie": f"portal_session={tokens[1]}",
                }),
            ), timeout=15)

    try:
        saved, created = asyncio.run(submit_both())
        assert saved.status_code == created.status_code == 303, (saved.text, created.text)
        assert price_rows(pr25, product) == {"M": 350_000, "L": 280_000}
    finally:
        pr25.sql("""
            DELETE FROM catalog.variant WHERE variant_product_key = $1
            AND variant_size_key = (SELECT size_key FROM catalog.size WHERE size_name = 'L')
        """, product.key)
