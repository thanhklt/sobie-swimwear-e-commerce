import asyncio
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

import pytest

from app.main import app
from app.modules.promotion.routers import _portal as router
from app.modules.promotion.services import home_vouchers, listing
from app.modules.reporting.services import top_sellers as reporting


@pytest.fixture
def promotions(pr25):
    now = datetime.now(UTC)
    with ExitStack() as cleanup:
        def create(kind="CODE", *, order=None, status="ENABLED", used=0, starts=-1, ends=1, percent=15):
            campaign_key = pr25.sql("""
                INSERT INTO promotion.campaign (
                    campaign_id, campaign_name, campaign_budget_amount,
                    campaign_start_date, campaign_end_date
                )
                SELECT 'CD-' || suffix, 'Chiến dịch UC-30 ' || suffix, 10000000, $1, $2
                FROM generate_series(9999, 9000, -1) AS suffix
                WHERE NOT EXISTS (SELECT 1 FROM promotion.campaign WHERE campaign_id = 'CD-' || suffix)
                LIMIT 1 RETURNING campaign_key
            """, now + timedelta(days=starts), now + timedelta(days=ends))[0][0]
            cleanup.callback(pr25.sql, "DELETE FROM promotion.campaign WHERE campaign_key = $1", campaign_key)
            key, promotion_id = pr25.sql("""
                INSERT INTO promotion.promotion (
                    promotion_id, promotion_campaign_key, promotion_type, promotion_quantity,
                    promotion_used_amount, promotion_status, promotion_home_order_no
                )
                SELECT 'KM-' || suffix, $1, $2, 3, $3, $4, $5
                FROM generate_series(9999, 9000, -1) AS suffix
                WHERE NOT EXISTS (SELECT 1 FROM promotion.promotion WHERE promotion_id = 'KM-' || suffix)
                LIMIT 1 RETURNING promotion_key, promotion_id
            """, campaign_key, kind, used, status, order)[0]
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
        promotions(order=1, starts=1, ends=2)[1],
    ]
    response = pr25.client().get("/", headers={"Accept": "text/html"})
    assert response.status_code == 200
    codes = [coupon.code for coupon in response.context["home"].coupons]
    assert [code for code in codes if code in {first, tie, last}] == [
        *(code for _, code in sorted([(first_id, first), (tie_id, tie)])), last,
    ]
    assert all(code not in codes for code in excluded)
    assert f"{first}</strong> · Giảm 12,5% cho đơn từ 300.000₫" in response.text

    other_id, _ = promotions("ORDER")
    client = _promotion_client(pr25, monkeypatch)
    visible, hidden = (
        _promotion_list(client, home=state)["promotions"] for state in ("SHOWN", "HIDDEN")
    )
    assert {row["code"] for row in visible} == set(codes)
    assert set(excluded) <= {row["code"] for row in hidden}
    assert all(row["promotion_type"] == "CODE" and row["promotion_id"] != other_id for row in hidden)


# UC-30 AC-12: Đặt và gỡ thứ tự voucher trên trang chủ
def test_uc30_ac12_voucher_home_order(pr25, promotions, monkeypatch):
    voucher_id, _ = promotions()
    other_id, _ = promotions("ORDER")

    client = _promotion_client(pr25, monkeypatch)

    def order(promotion_id, value):
        response = client.post(f"/portal/promotion/promotions/{promotion_id}/home-order",
                               headers=pr25.origin, data={"home_order_no": value})
        assert response.status_code == 303
        return response.headers["location"]

    def row(promotion_id):
        return dict(pr25.sql("SELECT * FROM promotion.promotion WHERE promotion_id = $1", promotion_id)[0])

    previous = row(voucher_id)
    assert order(voucher_id, "4") == "/portal/promotion/promotions?kind=CODE"
    assert row(voucher_id) == {**previous, "promotion_home_order_no": 4}
    assert order(voucher_id, "") == "/portal/promotion/promotions?kind=CODE"
    assert row(voucher_id) == previous
    assert "error=" in order(voucher_id, "-1")
    assert "error=" in order(other_id, "7")
    assert row(other_id)["promotion_home_order_no"] is None



def _promotion_client(pr25, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, router._employee_only, lambda: None)
    return pr25.client()


def _promotion_list(client, **params):
    response = client.get("/portal/promotion/promotions", params=params, headers={"Accept": "application/json"})
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("initial_order", [None, 9000])
def test_uc30_ac12_batch_rejects_stale_order(pr25, promotions, monkeypatch, initial_order):
    voucher_id, _ = promotions(order=initial_order)
    promotions(order=9002, used=3)
    first_editor = _promotion_client(pr25, monkeypatch)
    second_editor = pr25.client()

    before = _promotion_list(first_editor, kind="CODE", sort="home_asc")
    ordered_ids = [row["promotion_id"] for row in before["promotions"] if row["home_order_no"] is not None]
    last_invalidation = AsyncMock()
    monkeypatch.setattr(home_vouchers.catalog, "invalidate_home_vouchers", last_invalidation)

    response = second_editor.post(
        f"/portal/promotion/promotions/{voucher_id}/home-order", headers=pr25.origin,
        data={"home_order_no": "9001"},
    )
    assert response.status_code == 303
    last_invalidation.assert_awaited_once()
    last_invalidation.reset_mock()

    def submit(version, ids):
        response = first_editor.post(
            "/portal/promotion/promotions/home-order",
            headers={**pr25.origin, "Content-Type": "application/x-www-form-urlencoded"},
            content=urlencode({
                "home_order_version": version,
                "promotion_id": ids,
                "return_to": "/portal/promotion/promotions?kind=CODE&home=SHOWN",
            }, doseq=True),
        )
        assert response.status_code == 303
        return parse_qs(urlsplit(response.headers["location"]).query)

    def saved_orders():
        return dict(pr25.sql("""
            SELECT promotion_id, promotion_home_order_no FROM promotion.promotion
            WHERE promotion_type = 'CODE' AND promotion_home_order_no IS NOT NULL
        """))

    current = saved_orders()
    assert current[voucher_id] == 9001
    for stale_version in (before["home_order_version"], ""):
        query = submit(stale_version, ordered_ids)
        assert query == {
            "kind": ["CODE"], "home": ["SHOWN"],
            "error": ["Thứ tự voucher đã thay đổi. Vui lòng tải lại danh sách trước khi lưu."],
        }
        assert saved_orders() == current
    last_invalidation.assert_not_awaited()

    try:
        version = _promotion_list(first_editor, kind="CODE", home="SHOWN")["home_order_version"]
        remaining_ids = sorted((pid for pid in current if pid != voucher_id), key=lambda pid: (current[pid], pid))
        assert "notice" in submit(version, [voucher_id, *remaining_ids])
        assert saved_orders()[voucher_id] == 1

        version = _promotion_list(first_editor, kind="CODE")["home_order_version"]
        assert "notice" in submit(version, [])
        assert saved_orders() == {}
        assert last_invalidation.await_count == 2
    finally:
        pr25.sql("""
            UPDATE promotion.promotion AS p SET promotion_home_order_no = previous.home_order_no
            FROM unnest($1::text[], $2::integer[]) AS previous(promotion_id, home_order_no)
            WHERE p.promotion_id = previous.promotion_id AND p.promotion_type = 'CODE'
        """, list(current), list(current.values()))


def test_uc09_ac27_home_filter_at_start_and_end(pr25, promotions):
    promotion_id, code = promotions(order=1)
    bounds = pr25.sql("""
        SELECT c.campaign_start_date, c.campaign_end_date
        FROM promotion.promotion p
        JOIN promotion.campaign c ON c.campaign_key = p.promotion_campaign_key
        WHERE p.promotion_id = $1
    """, promotion_id)[0]
    start, end = bounds

    async def check():
        for now, visible in (
            (start - timedelta(microseconds=1), False), (start, True), (end, False),
        ):
            async with pr25.sessions() as db:
                rows = await listing.list_promotions(pr25.sessions, "CODE", now=now)
                coupons, _ = await home_vouchers.home_vouchers(db, now)
            expected_filter = "SHOWN" if visible else "HIDDEN"
            selected = listing.filter_and_sort_promotions(rows, home=expected_filter)
            assert promotion_id in {row["promotion_id"] for row in selected}
            assert (code in {coupon[0] for coupon in coupons}) is visible

    asyncio.run(check())
