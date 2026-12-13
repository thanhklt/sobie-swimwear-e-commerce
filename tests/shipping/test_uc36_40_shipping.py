"""Kiểm tra tiêu chí UC-36 và UC-40 ở tầng nghiệp vụ."""

import asyncio
from contextlib import asynccontextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from app.database.dependencies import get_session_factory
from app.modules.ordering import errors
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.services import invoice_jobs, shipping_status, staff_orders


@asynccontextmanager
async def _savepoint():
    yield


def _patch_tx(monkeypatch, module):
    @asynccontextmanager
    async def passthrough(_db):
        yield _db
    monkeypatch.setattr(module, "transaction", passthrough)


def _shipping_order(status):
    return {"order_key": "order-key", "order_code": "7K3M9Q2X", "order_status": status,
            "order_payment_status": "UNPAID", "order_shipping_fee": 30_000,
            "order_total_price": 480_000, "order_discount_amount": 50_000,
            "order_customer_name": "Khách Demo", "order_customer_phone_number": "0900000000",
            "order_customer_house_number": "1 Đường A", "order_customer_ward": "Phường B",
            "order_customer_city": "TP.HCM", "order_customer_country": "Việt Nam",
            "order_account_key": "account-key", "order_payment_key": "payment-key",
            "payment_name": "COD"}


def test_uc36_webhook_payload_contains_no_customer_pii(monkeypatch):
    _patch_tx(monkeypatch, shipping_status)
    monkeypatch.setattr(order_repository, "read_a_order_for_shipping_update",
                        lambda *_args: asyncio.sleep(0, result=_shipping_order("AWAITING_PICKUP")))
    monkeypatch.setattr(order_repository, "update_a_order_shipping_status", lambda *_args: asyncio.sleep(0))
    from app.modules.shipping.services import simulator as shipping_service
    result = asyncio.run(shipping_service.update_simulator_status(
        lambda: nullcontext(object()), "7k3m9q2x", "received",
    ))
    assert result.model_dump() == {
        "order_code": "7K3M9Q2X",
        "status": "SHIPPING",
        "status_label": "Đang giao",
        "is_terminal": False,
    }


def test_uc36_ac3_received_order_changes_to_shipping(monkeypatch):
    _patch_tx(monkeypatch, shipping_status)
    monkeypatch.setattr(order_repository, "read_a_order_for_shipping_update",
                        lambda *_args: asyncio.sleep(0, result=_shipping_order("AWAITING_PICKUP")))
    monkeypatch.setattr(order_repository, "read_order_details_for_delivery",
                        lambda *_args: asyncio.sleep(0, result=[]))
    changed = []
    async def update(*args):
        changed.append(args[2:])
    monkeypatch.setattr(order_repository, "update_a_order_shipping_status", update)
    assert asyncio.run(shipping_status.update_shipping_status(object(), "7k3m9q2x", "received")) == "Đang giao"
    assert changed == [("AWAITING_PICKUP", "SHIPPING")]


def test_uc36_ac4_delivery_creates_invoice_and_sets_cod_paid(monkeypatch):
    _patch_tx(monkeypatch, shipping_status)
    lines = [
        {
            "order_detail_variant_key": "variant-a", "order_detail_quantity": 3,
            "order_detail_unit_price": 100_000, "order_detail_net_amount": 299_998,
        },
        {
            "order_detail_variant_key": "variant-b", "order_detail_quantity": 2,
            "order_detail_unit_price": 120_000, "order_detail_net_amount": 150_002,
        },
    ]
    monkeypatch.setattr(order_repository, "read_a_order_for_shipping_update",
                        lambda *_args: asyncio.sleep(0, result=_shipping_order("SHIPPING")))
    monkeypatch.setattr(order_repository, "read_order_details_for_delivery",
                        lambda *_args: asyncio.sleep(0, result=lines))
    monkeypatch.setattr(invoice_jobs.catalog_facade, "invoice_variant_details",
                        lambda *_args: asyncio.sleep(0, result={}))
    monkeypatch.setattr(invoice_jobs.identity_facade, "account_email",
                        lambda *_args: asyncio.sleep(0, result="guest@example.test"))
    order = _shipping_order("DELIVERED") | {"order_payment_status": "PAID"}
    _patch_tx(monkeypatch, invoice_jobs)
    job = SimpleNamespace(invoice_job_order_key=order["order_key"])
    db = SimpleNamespace(begin_nested=lambda: _savepoint(), delete=AsyncMock())
    monkeypatch.setattr(order_repository, "update_a_order_cod_paid", AsyncMock())
    monkeypatch.setattr(invoice_repository, "create_a_invoice_job", AsyncMock())
    monkeypatch.setattr(invoice_repository, "read_a_invoice_job_for_update", AsyncMock(return_value=job))
    monkeypatch.setattr(invoice_repository, "read_a_invoice_exists_for_order", AsyncMock(return_value=False))
    monkeypatch.setattr(order_repository, "read_a_delivered_order", AsyncMock(return_value=order))
    invoices, changed = [], []
    async def save_invoice(_db, order, snapshot):
        invoices.append(snapshot)
    async def update(*args): changed.append(args[2:])
    monkeypatch.setattr(invoice_repository, "create_a_invoice", save_invoice)
    monkeypatch.setattr(order_repository, "update_a_order_shipping_status", update)
    asyncio.run(shipping_status.update_shipping_status(db, "7K3M9Q2X", "delivered"))
    order_repository.update_a_order_cod_paid.assert_awaited_once_with(db, order["order_key"])
    invoice_repository.create_a_invoice_job.assert_awaited_once_with(db, order["order_key"])
    db.delete.assert_awaited_once_with(job)
    snapshot, = invoices
    assert snapshot["order_code"] == "7K3M9Q2X"
    assert snapshot["total_payment"] == 480_000
    assert snapshot["payment_method"] == "COD"
    assert snapshot["payment_status"] == "PAID"
    assert snapshot["customer"]["email"] == "guest@example.test"
    split, uniform = snapshot["items"]
    assert split["discounted_unit_price"] is None
    assert split["unit_price_groups"] == [
        {"quantity": 2, "unit_price": 99_999}, {"quantity": 1, "unit_price": 100_000},
    ]
    assert uniform["discounted_unit_price"] == 75_001
    assert uniform["unit_price_groups"] == [{"quantity": 2, "unit_price": 75_001}]
    for item in snapshot["items"]:
        groups = item["unit_price_groups"]
        assert sum(group["quantity"] for group in groups) == item["quantity"]
        assert sum(group["quantity"] * group["unit_price"] for group in groups) == item["line_total"]
    assert changed == [("SHIPPING", "DELIVERED")]


def test_uc36_ac5_failed_delivery_restocks_once(monkeypatch):
    _patch_tx(monkeypatch, shipping_status)
    monkeypatch.setattr(order_repository, "read_a_order_for_shipping_update",
                        lambda *_args: asyncio.sleep(0, result=_shipping_order("SHIPPING")))
    lines = [{"order_detail_variant_key": "variant-key", "order_detail_quantity": 2}]
    monkeypatch.setattr(order_repository, "read_order_details_for_delivery",
                        lambda *_args: asyncio.sleep(0, result=lines))
    restocked, changed = [], []
    async def restore(_db, rows): restocked.extend(rows)
    async def update(*args): changed.append(args[2:])
    monkeypatch.setattr(shipping_status.inventory_facade, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(order_repository, "update_a_order_shipping_status", update)
    asyncio.run(shipping_status.update_shipping_status(object(), "7K3M9Q2X", "failed"))
    assert restocked == [("variant-key", 2)]
    assert changed == [("SHIPPING", "DELIVERY_FAILED")]


def test_uc36_ac6_stale_order_status_is_rejected(monkeypatch):
    _patch_tx(monkeypatch, shipping_status)
    monkeypatch.setattr(order_repository, "read_a_order_for_shipping_update",
                        lambda *_args: asyncio.sleep(0, result=_shipping_order("DELIVERED")))
    with pytest.raises(errors.ShippingStatusConflict, match="không thể thực hiện") as err:
        asyncio.run(shipping_status.update_shipping_status(object(), "7K3M9Q2X", "failed"))
    assert err.value.status == "DELIVERED"


def test_uc36_api_auth_and_stale_status(monkeypatch):
    from fastapi.testclient import TestClient
    from app.config.settings import Config
    from app.main import app
    from app.modules.shipping.routers import internal_shipping as shipping_router

    async def update(_db, _code, _action):
        raise errors.ShippingStatusConflict("DELIVERED")

    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(Config, "SHIPPING_MOCK_TOKEN", "test-token")
    monkeypatch.setattr(shipping_status, "update_shipping_status", update)
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, fake_db)
    client = TestClient(app)
    path = shipping_router.WEBHOOK_SHIPPING_PATH
    payload = {"order_code": "7K3M9Q2X", "action": "failed"}
    assert client.post(path, json=payload).status_code == 401
    assert client.get("/api/v1/internal/shipping/orders").status_code == 404
    headers = {"Authorization": "Bearer test-token"}
    assert client.post(path, json={**payload, "action": "invalid"}, headers=headers).status_code == 422
    response = client.post(path, json=payload, headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["status"] == "DELIVERED"
    assert response.json()["detail"]["is_terminal"] is True


def test_uc40_ac1_handoff_writes_only_confirmed_order(monkeypatch):
    _patch_tx(monkeypatch, staff_orders)
    calls, pushed = [], []
    async def handoff(_db, code, employee_key):
        calls.append((code, employee_key))
        return "order-key"
    async def push(code):
        pushed.append(code)
    monkeypatch.setattr(order_repository, "update_a_order_to_awaiting_pickup", handoff)
    monkeypatch.setattr(staff_orders.shipping_facade, "notify_order_handed_off", push)
    assert asyncio.run(staff_orders.handoff_order(_savepoint, "7k3m9q2x", "employee-key"))
    assert calls == [("7K3M9Q2X", "employee-key")]
    assert pushed == ["7K3M9Q2X"]


def test_uc40_e3_handoff_rolls_back_when_carrier_unavailable(monkeypatch):
    from app.modules.shipping.errors import ShippingCarrierError

    tx_events = []

    @asynccontextmanager
    async def tracked_tx(_db):
        tx_events.append("enter")
        try:
            yield _db
        except Exception:
            tx_events.append("rollback")
            raise
        tx_events.append("commit")

    monkeypatch.setattr(staff_orders, "transaction", tracked_tx)
    monkeypatch.setattr(order_repository, "update_a_order_to_awaiting_pickup",
                        lambda *_a, **_k: asyncio.sleep(0, result="order-key"))

    async def fail_push(_code):
        raise ShippingCarrierError("Không thể kết nối hệ thống GHTK, vui lòng thử lại.")

    monkeypatch.setattr(staff_orders.shipping_facade, "notify_order_handed_off", fail_push)
    with pytest.raises(ShippingCarrierError, match="GHTK"):
        asyncio.run(staff_orders.handoff_order(_savepoint, "7K3M9Q2X", "employee-key"))
    assert tx_events == ["enter", "rollback"]


def test_shipping_carrier_webhook_outbound_push_and_cancel(monkeypatch):
    from app.config.settings import Config
    from app.modules.shipping.errors import ShippingCarrierError
    from app.modules.shipping.services import carrier_webhook

    sent = []

    async def fake_post(url, *, payload, token, timeout=5.0):
        sent.append((url, payload, token))
        return 201 if url.endswith("/api/shipments") else 200

    monkeypatch.setattr(Config, "SHIPPING_CARRIER_BASE_URL", "http://ghtk.test:8001/")
    monkeypatch.setattr(Config, "SHIPPING_MOCK_TOKEN", "shared-secret")
    monkeypatch.setattr(carrier_webhook, "_post_to_carrier", fake_post)

    asyncio.run(carrier_webhook.notify_order_handed_off("7k3m9q2x"))
    asyncio.run(carrier_webhook.notify_order_cancelled("7k3m9q2x"))
    assert sent == [
        ("http://ghtk.test:8001/api/shipments", {"order_code": "7K3M9Q2X"}, "shared-secret"),
        ("http://ghtk.test:8001/api/shipments/7K3M9Q2X/cancel", None, "shared-secret"),
    ]

    async def unavailable(_url, *, payload, token, timeout=5.0):
        raise ShippingCarrierError("timeout")

    monkeypatch.setattr(carrier_webhook, "_post_to_carrier", unavailable)
    with pytest.raises(ShippingCarrierError):
        asyncio.run(carrier_webhook.notify_order_handed_off("7K3M9Q2X"))


def test_uc40_e3_handoff_route_shows_carrier_unavailable_flash(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.identity.facade import Role
    from app.modules.ordering.routers import portal_orders
    from app.modules.shipping.errors import ShippingCarrierError

    async def fail_handoff(_sf, _code, _emp):
        raise ShippingCarrierError("Không thể kết nối hệ thống GHTK, vui lòng thử lại.")

    monkeypatch.setitem(app.dependency_overrides, portal_orders._employee_auth, lambda: SimpleNamespace(
        account_key="emp-key", role=Role.EMPLOYEE,
    ))
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: lambda: nullcontext(object()))
    monkeypatch.setattr(portal_orders.staff_orders, "handoff_order", fail_handoff)

    client = TestClient(app, follow_redirects=False)
    response = client.post(
        "/portal/ordering/orders/7K3M9Q2X/handoff",
        headers={"Origin": "http://testserver"},
        data={"next": "/portal/ordering/orders?status=CONFIRMED"},
    )
    assert response.status_code == 303
    assert "error=carrier_unavailable" in response.headers["location"]


def test_uc40_e1_reports_actual_status_when_already_awaiting_pickup(monkeypatch):
    _patch_tx(monkeypatch, staff_orders)
    monkeypatch.setattr(order_repository, "update_a_order_to_awaiting_pickup",
                        lambda *_a, **_k: asyncio.sleep(0, result=None))
    monkeypatch.setattr(order_repository, "read_a_order_status_by_code",
                        lambda *_a, **_k: asyncio.sleep(0, result="AWAITING_PICKUP"))
    with pytest.raises(ValueError, match="Chờ lấy hàng") as err:
        asyncio.run(staff_orders.handoff_order(_savepoint, "7K3M9Q2X", "employee-key"))
    assert "Không tìm thấy" not in str(err.value)


def test_uc40_e2_reports_not_found_distinct_from_e1(monkeypatch):
    _patch_tx(monkeypatch, staff_orders)
    monkeypatch.setattr(order_repository, "update_a_order_to_awaiting_pickup",
                        lambda *_a, **_k: asyncio.sleep(0, result=None))
    monkeypatch.setattr(order_repository, "read_a_order_status_by_code",
                        lambda *_a, **_k: asyncio.sleep(0, result=None))
    with pytest.raises(LookupError, match="Không tìm thấy đơn"):
        asyncio.run(staff_orders.handoff_order(_savepoint, "ZZZZZZZZ", "employee-key"))


def test_uc36_webhook_updates_order_and_rejects_missing_order(monkeypatch):
    from fastapi.testclient import TestClient
    from app.config.settings import Config
    from app.main import app
    from app.modules.shipping.routers import internal_shipping as shipping_router

    async def missing(_db, _code, _action):
        raise LookupError("Không tìm thấy đơn hàng.")

    monkeypatch.setattr(Config, "SHIPPING_MOCK_TOKEN", "test-token")
    monkeypatch.setattr(shipping_status, "update_shipping_status", missing)
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: lambda: nullcontext(object()))
    client = TestClient(app)
    response = client.post(
        shipping_router.WEBHOOK_SHIPPING_PATH,
        json={"order_code": "7K3M9Q2X", "action": "received"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 404


def test_delivery_invoice_cod_guard_in_postgresql():
    import os
    from sqlalchemy import text

    if not os.environ.get("DATABASE_URL"):
        pytest.skip("Set DATABASE_URL to run the PostgreSQL integration check.")

    async def check():
        from app.database.engine import engine, session_factory

        class RollbackCheck(Exception):
            pass

        async with session_factory() as db:
            try:
                async with db.begin():
                    rows = (await db.exec(text('''
                        SELECT o.order_key, o.order_code, o.order_payment_key, p.payment_name
                        FROM ordering."order" o
                        JOIN ordering.payment p ON p.payment_key = o.order_payment_key
                        WHERE o.order_code IN ('S5D00003', 'S5D00005')
                    '''))).mappings().all()
                    if len(rows) < 2:
                        pytest.skip("The PostgreSQL seed must include two demo orders.")
                    qr_payment = (await db.exec(text('''
                        SELECT payment_key FROM ordering.payment WHERE payment_name = 'QR'
                    '''))).mappings().one()
                    cod, qr = rows
                    await db.exec(text('''
                        UPDATE ordering."order"
                        SET order_payment_key = :qr_payment_key, order_payment_status = 'UNPAID'
                        WHERE order_key = :qr_key
                    '''), params={"qr_payment_key": qr_payment["payment_key"], "qr_key": qr["order_key"]})
                    await db.exec(text('''
                        UPDATE ordering."order" SET order_payment_status = 'UNPAID'
                        WHERE order_key = :cod_key
                    '''), params={"cod_key": cod["order_key"]})

                    await order_repository.update_a_order_cod_paid(db, cod["order_key"])
                    await order_repository.update_a_order_cod_paid(db, qr["order_key"])
                    statuses = (await db.exec(text('''
                        SELECT o.order_code, o.order_payment_status
                        FROM ordering."order" o
                        WHERE o.order_key IN (:cod_key, :qr_key)
                    '''), params={"cod_key": cod["order_key"], "qr_key": qr["order_key"]})).mappings().all()
                    state_by_code = {row["order_code"]: row["order_payment_status"] for row in statuses}
                    assert state_by_code[cod["order_code"]] == "PAID"
                    assert state_by_code[qr["order_code"]] == "UNPAID"
                    raise RollbackCheck
            except RollbackCheck:
                pass
        await engine.dispose()

    asyncio.run(check())
