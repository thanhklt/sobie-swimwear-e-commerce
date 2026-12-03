from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.main import app
from app.modules.promotion import router
from app.modules.reporting import service as reporting


@pytest.fixture
def promotions(pr25):
    now = datetime.now(UTC)
    with ExitStack() as cleanup:
        def create(kind="CODE", *, order=None, status="ENABLED", used=0, starts=-1, ends=1, percent=15):
            key, promotion_id = pr25.sql("""
                INSERT INTO promotion.promotion (
                    promotion_id, promotion_type, promotion_quantity, promotion_used_amount,
                    promotion_start_date, promotion_end_date, promotion_status, promotion_home_order_no
                )
                SELECT 'KM-' || suffix, $1, 3, $2, $3, $4, $5, $6
                FROM generate_series(9999, 9000, -1) AS suffix
                WHERE NOT EXISTS (SELECT 1 FROM promotion.promotion WHERE promotion_id = 'KM-' || suffix)
                LIMIT 1 RETURNING promotion_key, promotion_id
            """, kind, used, now + timedelta(days=starts), now + timedelta(days=ends), status, order)[0]
            cleanup.callback(pr25.sql, "DELETE FROM promotion.promotion WHERE promotion_key = $1", key)
            code = f"HOME-{uuid4().hex}"
            if kind == "CODE":
                pr25.sql("""
                    INSERT INTO promotion.code_promotion (
                        promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price
                    ) VALUES ($1, $2, $3, 300000)
                """, key, code, percent)
            else:
                pr25.sql("""
                    INSERT INTO promotion.order_promotion (
                        promotion_key, order_promotion_discount_percentage, order_promotion_thresh_price
                    ) VALUES ($1, $2, 300000)
                """, key, percent)
            return promotion_id, code
        yield create


# UC-09 AC-27: Hiển thị voucher được chọn theo thứ tự
def test_uc09_ac27_home_vouchers_selected_order(pr25, promotions, monkeypatch):
    monkeypatch.setattr(reporting, "get_redis", lambda: AsyncMock(get=AsyncMock(return_value="[]")))
    first_id, first = promotions(order=1, percent=Decimal("12.50"))
    tie_id, tie = promotions(order=1)
    _, last = promotions(order=2)
    excluded = [
        promotions(order=1, starts=-2, ends=-1)[1], promotions(order=1, used=3)[1],
        promotions(order=1, status="DISABLED")[1], promotions()[1],
    ]
    response = pr25.client().get("/", headers={"Accept": "text/html"})
    assert response.status_code == 200
    codes = [coupon.code for coupon in response.context["home"].coupons]
    assert [code for code in codes if code in {first, tie, last}] == [
        *(code for _, code in sorted([(first_id, first), (tie_id, tie)])), last,
    ]
    assert all(code not in codes for code in excluded)
    assert f"{first}</strong> · Giảm 12,5% cho đơn từ 300.000₫" in response.text


# UC-30 AC-12: Đặt và gỡ thứ tự voucher trên trang chủ
def test_uc30_ac12_voucher_home_order(pr25, promotions, monkeypatch):
    voucher_id, _ = promotions()
    other_id, _ = promotions("ORDER")

    async def db():
        async with pr25.sessions() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, router._db, db)
    monkeypatch.setitem(app.dependency_overrides, router.employee_only, lambda: None)
    client = pr25.client()

    def order(promotion_id, value):
        response = client.post(f"/admin/promotions/{promotion_id}/home-order",
                               headers=pr25.origin, data={"home_order_no": value})
        assert response.status_code == 303
        return response.headers["location"]

    def row(promotion_id):
        return dict(pr25.sql("SELECT * FROM promotion.promotion WHERE promotion_id = $1", promotion_id)[0])

    previous = row(voucher_id)
    assert order(voucher_id, "4") == "/admin/promotions?kind=CODE"
    assert row(voucher_id) == {**previous, "promotion_home_order_no": 4}
    assert order(voucher_id, "") == "/admin/promotions?kind=CODE"
    assert row(voucher_id) == previous
    assert "error=" in order(voucher_id, "-1")
    assert "error=" in order(other_id, "7")
    assert row(other_id)["promotion_home_order_no"] is None
