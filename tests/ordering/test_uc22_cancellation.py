"""Nghiệm thu UC-22 qua HTTP và transaction PostgreSQL."""

import asyncio
import os
from functools import partial
from queue import Queue
from secrets import choice
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import asyncpg
import pytest
from sqlalchemy import func
from sqlmodel import select

from app.modules.ordering.services import cancellation as cancellation_service
from app.modules.promotion.services import discounts as promotion_service


@pytest.fixture
def orders(pr25, request):
    def saved(sql, params, cleanup_sql):
        key = pr25.sql(sql, *params)[0][0]
        request.addfinalizer(partial(pr25.sql, cleanup_sql, key))
        return key

    def promotion(kind):
        campaign_key = saved("""
            INSERT INTO promotion.campaign (
                campaign_id, campaign_name, campaign_budget_amount, campaign_used_amount,
                campaign_start_date, campaign_end_date
            )
            SELECT 'CD-' || n, 'Chiến dịch kiểm thử UC-22', 10000000, 60000,
                   now() - interval '1 day', now() + interval '1 day'
            FROM generate_series(9000, 9999) AS n
            WHERE NOT EXISTS (SELECT 1 FROM promotion.campaign WHERE campaign_id = 'CD-' || n)
            LIMIT 1 RETURNING campaign_key
        """, (), "DELETE FROM promotion.campaign WHERE campaign_key = $1")
        key = saved("""
            INSERT INTO promotion.promotion (
                promotion_id, promotion_campaign_key, promotion_type, promotion_quantity,
                promotion_used_amount
            )
            SELECT 'KM-' || n, $2, $1, 10, 1
            FROM generate_series(9000, 9999) AS n
            WHERE NOT EXISTS (SELECT 1 FROM promotion.promotion WHERE promotion_id = 'KM-' || n)
            LIMIT 1 RETURNING promotion_key
        """, (kind, campaign_key), "DELETE FROM promotion.promotion WHERE promotion_key = $1")
        if kind == "CODE":
            pr25.sql("""
                INSERT INTO promotion.code_promotion (
                    promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price
                ) VALUES ($1, $2, 10, 0)
            """, key, f"TEST-{uuid4().hex}")
        else:
            pr25.sql("""
                INSERT INTO promotion.order_promotion (
                    promotion_key, order_promotion_discount_percentage, order_promotion_thresh_price
                ) VALUES ($1, 10, 0)
            """, key)
        return key

    def create(owner, *, status="PENDING", payment="COD", paid=False, discount=None):
        discount_key = promotion(discount) if discount else None
        variant = pr25.product(variants=(("M", 300_000, 3),)).sizes["M"]
        code = "".join(choice("0123456789ABCDEFGHJKMNPQRSTVWXYZ") for _ in range(8))
        key = saved("""
            INSERT INTO ordering."order" (
                order_code, order_account_key, order_payment_key, order_customer_name,
                order_customer_phone_number, order_customer_house_number, order_customer_ward, order_customer_city,
                order_shipping_fee, order_total_price, order_status, order_payment_status,
                order_order_promotion_key, order_code_promotion_key
            )
            SELECT $1, $2, payment_key, 'Khách thử', '0900000000', '1 Đường A', 'Phường B', 'Đà Nẵng',
                12000, 612000, $4, $5, $6, $7
            FROM ordering.payment WHERE payment_name = $3 RETURNING order_key
        """, (
            code, owner.key, payment, status, "PAID" if paid else "UNPAID",
            discount_key if discount == "ORDER" else None, discount_key if discount == "CODE" else None,
        ), 'DELETE FROM ordering."order" WHERE order_key = $1')
        pr25.sql("""
            INSERT INTO ordering.order_detail (
                order_detail_order_key, order_detail_variant_key, order_detail_quantity,
                order_detail_unit_price, order_detail_cost_price, order_detail_net_amount
            ) VALUES ($1, $2, 2, 300000, 150000, 600000)
        """, key, variant)
        return SimpleNamespace(
            key=key, code=code, variant=variant, promotion=discount_key,
            detail=f"/account/orders/{code}", employee_detail=f"/portal/ordering/orders/{code}",
        )

    def employee():
        suffix = uuid4().hex.upper()
        key = saved("""
            INSERT INTO identity.account (
                account_id, account_role_key, account_email, account_hash_password,
                account_name, account_phone_number, account_date_of_birth
            )
            SELECT $1, role_key, $2, crypt('test-uc22', gen_salt('bf', 4)),
                'Nhân viên thử', $3, DATE '1990-01-01'
            FROM identity.role WHERE role_code = 'employee' RETURNING account_key
        """, (
            f"NV-TEST{suffix[:8]}-20261130-0001", f"employee-{suffix}@example.test",
            f"08{int(suffix[:8], 16) % 100_000_000:08d}",
        ), "DELETE FROM identity.account WHERE account_key = $1")
        browser = pr25.client(SimpleNamespace(key=key))
        browser.cookies.set("portal_session", browser.cookies.pop("storefront_session"))
        return key, browser

    def state(order):
        order_row = pr25.sql("""
            SELECT order_status, order_payment_status
            FROM ordering."order" WHERE order_key = $1
        """, order.key)[0]
        stock = pr25.sql("SELECT variant_quantity FROM catalog.variant WHERE variant_key = $1", order.variant)
        history = pr25.sql("""
            SELECT order_status_history_from_value, order_status_history_to_value,
                order_status_history_source, order_status_history_changed_by_key, order_status_history_note
            FROM ordering.order_status_history WHERE order_status_history_order_key = $1
        """, order.key)
        used = (
            pr25.sql("SELECT promotion_used_amount FROM promotion.promotion WHERE promotion_key = $1", order.promotion)[0][0]
            if order.promotion else None
        )
        return tuple(order_row), stock[0][0], [tuple(row) for row in history], used

    return SimpleNamespace(create=create, employee=employee, state=state)


def cancel(browser, root, origin, *, reason=None):
    return browser.post(f"{root}/cancel", headers=origin, data={"reason": reason} if reason is not None else None)


def message(response):
    assert response.status_code == 303
    return parse_qs(urlsplit(response.headers["location"]).query)


@pytest.mark.parametrize("discount", ["CODE", "ORDER"])
def test_uc22_ac1_ac2_ac3_ac4_ac14_customer_cancels_once(pr25, orders, discount):
    owner = pr25.customer()
    order = orders.create(owner, discount=discount)
    browser = pr25.client(owner)

    assert message(cancel(browser, order.detail, pr25.origin)) == {"cancelled": ["1"]}
    expected = (("CANCELLED", "UNPAID"), 5, [("PENDING", "CANCELLED", "CUSTOMER", owner.key, None)], 0)
    assert orders.state(order) == expected
    rejected = cancel(browser, order.detail, pr25.origin)
    assert message(rejected)["cancel_error"] == ["status_cancelled"]
    assert "Đơn đang ở trạng thái Đã hủy. Không thể hủy đơn." in browser.get(rejected.headers["location"]).text
    assert orders.state(order) == expected


@pytest.mark.parametrize("status", ["CONFIRMED", "AWAITING_PICKUP"])
def test_uc22_ac8_ac10_ac12_employee_cancellation_reason_is_private(pr25, orders, status, monkeypatch):
    from app.modules.ordering.services import cancellation as cancel_svc

    carrier_cancelled = []
    monkeypatch.setattr(
        cancel_svc.shipping_facade,
        "notify_order_cancelled",
        lambda code: asyncio.sleep(0, result=carrier_cancelled.append(code)),
    )
    employee_key, employee_browser = orders.employee()
    owner = pr25.customer()
    order = orders.create(owner, status=status)
    reason = "Khách gọi điện đổi ý"

    cancelled = cancel(employee_browser, order.employee_detail, pr25.origin, reason=reason)
    assert message(cancelled) == {"notice": ["cancelled"], "selected": [order.code]}
    assert orders.state(order) == (
        ("CANCELLED", "UNPAID"), 5, [(status, "CANCELLED", "EMPLOYEE", employee_key, reason)], None,
    )
    detail = employee_browser.get(cancelled.headers["location"])
    assert detail.status_code == 200
    assert order.code in detail.text
    assert reason in detail.text
    assert reason not in pr25.client(owner).get(order.detail).text
    if status == "AWAITING_PICKUP":
        assert carrier_cancelled == [order.code]
    else:
        assert carrier_cancelled == []


def test_uc22_ac5_ac9_ac11_e4_reject_invalid_cancellation(pr25, orders):
    _, employee_browser = orders.employee()
    owner = pr25.customer()
    visitor = pr25.client(pr25.customer())
    order = orders.create(owner, status="CONFIRMED")

    assert cancel(visitor, order.detail, pr25.origin).status_code == 404
    assert message(cancel(pr25.client(owner), order.detail, pr25.origin))["cancel_error"] == ["status_confirmed"]
    invalid = cancel(employee_browser, order.employee_detail, pr25.origin, reason="  ")
    assert invalid.status_code == 422
    assert 'id="list-cancel-error"' in invalid.text
    assert "Vui lòng nhập lý do hủy." in invalid.text
    assert orders.state(order) == (("CONFIRMED", "UNPAID"), 3, [], None)

    pr25.sql('UPDATE ordering."order" SET order_status = \'SHIPPING\' WHERE order_key = $1', order.key)
    shipping = employee_browser.get(order.employee_detail, follow_redirects=True)
    assert shipping.status_code == 200
    assert f'data-selected-order="{order.code}"' in shipping.text
    assert "data-open-list-cancel" not in shipping.text.split('id="order-detail-title"', 1)[1].split("</section>", 1)[0]
    response = cancel(employee_browser, order.employee_detail, pr25.origin, reason="Xin hủy")
    assert message(response)["cancel_error"] == ["status_shipping"]
    assert "Đơn đang ở trạng thái Đang giao. Không thể hủy đơn." in employee_browser.get(response.headers["location"]).text
    assert orders.state(order) == (("SHIPPING", "UNPAID"), 3, [], None)


def test_uc22_ac6_qr_paid_remains_paid_after_cancellation(pr25, orders):
    owner = pr25.customer()
    order = orders.create(owner, payment="QR", paid=True)
    browser = pr25.client(owner)

    assert "hoàn tiền" in browser.get(order.detail).text.lower()
    assert message(cancel(browser, order.detail, pr25.origin)) == {"cancelled": ["1"]}
    assert orders.state(order)[0] == ("CANCELLED", "PAID")
    assert not pr25.sql("""
        SELECT 1 FROM payment.bank_transaction WHERE bank_transaction_order_key = $1
    """, order.key)


def test_uc22_ac13_rolls_back_stock_when_promotion_refund_fails(pr25, orders, monkeypatch):
    owner = pr25.customer()
    order = orders.create(owner, discount="CODE")
    before = orders.state(order)

    async def fail(_db, _key):
        raise ValueError("Không thể hoàn lượt.")

    monkeypatch.setattr(promotion_service, "refund_promotion", fail)
    response = cancel(pr25.client(owner), order.detail, pr25.origin)
    assert message(response)["cancel_error"] == ["failed"]
    assert orders.state(order) == before


def test_uc22_ac7_waits_for_concurrent_status_change(pr25, orders, monkeypatch):
    owner = pr25.customer()
    order = orders.create(owner)
    browser = pr25.client(owner)
    pid_queue = Queue()
    original_lock = cancellation_service.order_repository.read_a_order_for_update

    async def report_pid(db, *args, **kwargs):
        pid_queue.put((await db.exec(select(func.pg_backend_pid()))).one())
        return await original_lock(db, *args, **kwargs)

    monkeypatch.setattr(cancellation_service.order_repository, "read_a_order_for_update", report_pid)

    async def race():
        conn = await asyncpg.connect(os.environ["UC01_TEST_DATABASE_URL"])
        try:
            async with conn.transaction():
                await conn.fetchval('SELECT order_key FROM ordering."order" WHERE order_key = $1 FOR UPDATE', order.key)
                cancelled = asyncio.create_task(asyncio.to_thread(cancel, browser, order.detail, pr25.origin))
                cancel_pid = await asyncio.to_thread(pid_queue.get, True, 5)
                async with asyncio.timeout(5):
                    while not await conn.fetchval("SELECT pg_backend_pid() = ANY(pg_blocking_pids($1))", cancel_pid):
                        await asyncio.sleep(0.01)
                await conn.execute('UPDATE ordering."order" SET order_status = \'CONFIRMED\' WHERE order_key = $1', order.key)
            return await asyncio.wait_for(cancelled, timeout=5)
        finally:
            await conn.close()

    assert message(asyncio.run(race()))["cancel_error"] == ["status_confirmed"]
    assert orders.state(order) == (("CONFIRMED", "UNPAID"), 3, [], None)
