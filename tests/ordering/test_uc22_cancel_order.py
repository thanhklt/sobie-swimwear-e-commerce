"""Kiểm tra tiêu chí hủy đơn của Nhân viên (UC-22)."""

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from app.modules.ordering import repository as ordering_repository
from app.modules.ordering import service as ordering_service


def _patch_tx(monkeypatch):
    @asynccontextmanager
    async def passthrough(_db):
        yield _db

    monkeypatch.setattr(ordering_service, "transaction", passthrough)


def _tracking_tx(monkeypatch, outcomes):
    @asynccontextmanager
    async def tracking(_db):
        try:
            yield _db
        except Exception:
            outcomes.append("rollback")
            raise
        else:
            outcomes.append("commit")

    monkeypatch.setattr(ordering_service, "transaction", tracking)


def _order(**overrides):
    order = {
        "order_key": "order-key",
        "order_code": "7K3M9Q2X",
        "order_status": "CONFIRMED",
        "order_payment_status": "UNPAID",
        "payment_name": "COD",
        "order_order_promotion_key": "order-promo",
        "order_code_promotion_key": "voucher-promo",
        "order_account_key": "customer-key",
    }
    order.update(overrides)
    return order


@contextmanager
def _client(monkeypatch, **methods):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.ordering import staff_router

    async def fake_db():
        yield object()

    app.dependency_overrides[staff_router.employee_only] = lambda: SimpleNamespace(account_key="employee-key")
    app.dependency_overrides[staff_router._db] = fake_db
    for name, value in methods.items():
        monkeypatch.setattr(staff_router.service, name, value)
    try:
        yield TestClient(app, follow_redirects=False)
    finally:
        app.dependency_overrides.pop(staff_router.employee_only, None)
        app.dependency_overrides.pop(staff_router._db, None)


def _wire_cancel(monkeypatch, order, lines, restocked, history, refunds):
    async def get_order(_db, code, *, for_update=False):
        assert for_update is True
        assert code == order["order_code"]
        return order

    async def cancel(_db, order_key, from_status):
        assert order_key == order["order_key"]
        assert from_status == order["order_status"]
        return 1

    async def load_lines(*_args, **_kwargs):
        return lines

    async def restore(_db, rows):
        restocked.extend(rows)

    async def add_history(_db, **kwargs):
        history.append(kwargs)

    async def refund(_db, promo_key):
        refunds.append(promo_key)

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "cancel_order", cancel)
    monkeypatch.setattr(ordering_service.repository, "order_lines_for_delivery", load_lines)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    monkeypatch.setattr(ordering_service.inventory_service, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(ordering_service.promotion_service, "refund_promotion", refund)


# UC-22 AC-8: Nhân viên hủy đơn kèm lý do
def test_uc22_ac8_staff_cancel_restocks_records_reason_and_refunds(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, history, refunds = [], [], []
    _wire_cancel(
        monkeypatch,
        _order(),
        [{"order_detail_variant_key": "red-m", "order_detail_quantity": 1}],
        restocked, history, refunds,
    )
    assert asyncio.run(ordering_service.cancel_order_by_staff(
        object(), "7K3M9Q2X", "employee-key", "Khách gọi điện đổi ý",
    )) == "CANCELLED"
    assert restocked == [("red-m", 1)]
    assert refunds == ["order-promo", "voucher-promo"]
    assert history == [{
        "order_key": "order-key",
        "from_value": "CONFIRMED",
        "to_value": "CANCELLED",
        "source": "EMPLOYEE",
        "changed_by": "employee-key",
        "note": "Khách gọi điện đổi ý",
    }]


# UC-22 AC-9: Bắt buộc nhập lý do
def test_uc22_ac9_blank_reason_does_not_cancel(monkeypatch):
    called = []

    async def get_order(*_args, **_kwargs):
        called.append("lock")
        return _order(order_status="PENDING")

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    with pytest.raises(ordering_service.CancelReasonError, match="Vui lòng nhập lý do hủy."):
        asyncio.run(ordering_service.cancel_order_by_staff(object(), "7K3M9Q2X", "employee-key", "   "))
    assert called == []


def test_uc22_ac9_reason_over_500_characters_is_rejected(monkeypatch):
    called = []

    async def get_order(*_args, **_kwargs):
        called.append("lock")

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    with pytest.raises(ordering_service.CancelReasonError, match="500"):
        asyncio.run(ordering_service.cancel_order_by_staff(
            object(), "7K3M9Q2X", "employee-key", "a" * 501,
        ))
    assert called == []


def test_uc22_ac9_blank_reason_is_shown_on_the_reason_field(monkeypatch):
    calls = []

    async def cancel(*_args, **_kwargs):
        calls.append(True)

    async def detail(_db, _code):
        return {
            "order_code": "7K3M9Q2X", "order_status": "PENDING", "status_label": "Chưa xử lý",
            "payment_label": "COD", "payment_status_label": "Chưa thanh toán",
            "customer_name": "A", "phone": "090", "email": "", "address": "HCM",
            "created_label": "01/12/2026 10:00", "lines": [], "line_count": 0, "history": [],
            "subtotal": 0, "discount_amount": 0, "shipping_fee": 0, "total": 0,
            "has_invoice": False, "invoice_id": None,
            "paid_qr": False, "can_confirm": True, "can_cancel": True,
            "can_handoff": False, "can_view_invoice": False,
        }

    with _client(monkeypatch, cancel_order_by_staff=cancel, get_staff_order=detail) as client:
        posted = client.post(
            "/api/v1/ordering/staff/orders/7K3M9Q2X/cancel",
            data={"reason": "   "},
            headers={"Origin": "http://testserver"},
        )
        assert posted.status_code == 303
        assert "field=reason" in posted.headers["location"]
        page = client.get(posted.headers["location"])
    assert calls == []
    assert page.status_code == 200
    assert "Vui lòng nhập lý do hủy." in page.text
    assert 'name="reason"' in page.text


# UC-22 AC-10: Nhân viên hủy đơn "Chờ lấy hàng"
def test_uc22_ac10_awaiting_pickup_cancel_leaves_the_simulator(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, history, refunds = [], [], []
    _wire_cancel(
        monkeypatch,
        _order(order_status="AWAITING_PICKUP", order_order_promotion_key=None, order_code_promotion_key=None),
        [],
        restocked, history, refunds,
    )
    assert asyncio.run(ordering_service.cancel_order_by_staff(
        object(), "7K3M9Q2X", "employee-key", "Hết bao bì",
    )) == "CANCELLED"
    assert history[0]["from_value"] == "AWAITING_PICKUP"
    assert history[0]["to_value"] == "CANCELLED"
    source = inspect.getsource(ordering_repository.shipping_orders)
    assert "AWAITING_PICKUP" in source
    assert "CANCELLED" not in source


# UC-22 AC-11: Không hủy được sau khi vận chuyển đã nhận hàng
def test_uc22_ac11_shipping_order_rejects_direct_cancel(monkeypatch):
    _patch_tx(monkeypatch)
    restocked = []

    async def get_order(*_args, **_kwargs):
        return _order(order_status="SHIPPING")

    async def cancel(*_args, **_kwargs):
        raise AssertionError("status must stay SHIPPING")

    async def restore(*_args, **_kwargs):
        restocked.append(True)

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "cancel_order", cancel)
    monkeypatch.setattr(ordering_service.inventory_service, "restore_failed_delivery_stock", restore)
    with pytest.raises(ValueError, match="Đang giao hàng"):
        asyncio.run(ordering_service.cancel_order_by_staff(
            object(), "7K3M9Q2X", "employee-key", "Muộn",
        ))
    assert restocked == []


def test_uc22_ac11_shipping_detail_has_no_cancel_button(monkeypatch):
    async def detail(_db, _code):
        return {
            "order_code": "B6TQ2R5D", "order_status": "SHIPPING", "status_label": "Đang giao hàng",
            "payment_label": "COD", "payment_status_label": "Chưa thanh toán",
            "customer_name": "A", "phone": "090", "email": "a@example.test", "address": "HCM",
            "created_label": "01/12/2026 10:00", "lines": [], "line_count": 0, "history": [],
            "subtotal": 1, "discount_amount": 0, "shipping_fee": 0, "total": 1,
            "has_invoice": False, "invoice_id": None,
            "paid_qr": False, "can_confirm": False, "can_cancel": False,
            "can_handoff": False, "can_view_invoice": False,
        }

    with _client(monkeypatch, get_staff_order=detail) as client:
        response = client.get("/api/v1/ordering/staff/orders/B6TQ2R5D")
    assert response.status_code == 200
    assert "Hủy đơn" not in response.text
    assert "Xem hóa đơn" not in response.text


# UC-22 AC-12: Khách không thấy lý do hủy
def test_uc22_ac12_customer_detail_hides_the_cancel_reason(monkeypatch):
    order = {
        "order_key": "order-key", "order_code": "7K3M9Q2X", "order_status": "CANCELLED",
        "order_payment_status": "UNPAID", "order_total_price": 100_000, "order_shipping_fee": 0,
        "order_discount_amount": 0, "order_created_date": datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
        "order_customer_name": "Khách A", "order_customer_phone_number": "0901234567",
        "order_customer_house_number": "1", "order_customer_ward": "P", "order_customer_city": "HCM",
        "payment_name": "COD",
    }

    @asynccontextmanager
    async def factory():
        yield object()

    async def get_order(*_args, **_kwargs):
        return order

    async def details(*_args, **_kwargs):
        return []

    async def history(*_args, **_kwargs):
        return [{
            "order_status_history_from_value": "PENDING",
            "order_status_history_to_value": "CANCELLED",
            "order_status_history_source": "EMPLOYEE",
            "order_status_history_note": "Nghi ngờ đơn ảo",
            "order_status_history_changed_time": datetime(2026, 12, 1, 4, 0, tzinfo=UTC),
        }]

    async def variants(*_args, **_kwargs):
        return {}

    monkeypatch.setattr(ordering_service.repository, "get_order_for_account", get_order)
    monkeypatch.setattr(ordering_service.repository, "list_order_details", details)
    monkeypatch.setattr(ordering_service.repository, "list_status_history", history)
    monkeypatch.setattr(ordering_service, "get_cart_variants", variants)
    result = asyncio.run(ordering_service.get_customer_order(factory, "customer-a", "7K3M9Q2X"))
    assert result["status_label"] == "Đã hủy"
    assert "Nghi ngờ đơn ảo" not in str(result)


# UC-22 AC-13: Hủy thất bại phải rollback
def test_uc22_ac13_restock_failure_rolls_back(monkeypatch):
    outcomes = []
    _tracking_tx(monkeypatch, outcomes)
    refunds, history = [], []

    async def get_order(*_args, **_kwargs):
        return _order(order_status="PENDING")

    async def cancel(*_args, **_kwargs):
        return 1

    async def lines(*_args, **_kwargs):
        return [{"order_detail_variant_key": "red-m", "order_detail_quantity": 2}]

    async def restore(*_args, **_kwargs):
        raise RuntimeError("restock failed")

    async def refund(*_args, **_kwargs):
        refunds.append(True)

    async def add_history(*_args, **_kwargs):
        history.append(True)

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "cancel_order", cancel)
    monkeypatch.setattr(ordering_service.repository, "order_lines_for_delivery", lines)
    monkeypatch.setattr(ordering_service.inventory_service, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(ordering_service.promotion_service, "refund_promotion", refund)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    with pytest.raises(RuntimeError, match="restock failed"):
        asyncio.run(ordering_service.cancel_order_by_staff(object(), "7K3M9Q2X", "employee-key", "Lỗi kho"))
    assert outcomes == ["rollback"]
    assert refunds == []
    assert history == []


# UC-22 AC-14: Hủy lặp không hoàn dữ liệu lần hai
def test_uc22_ac14_repeat_cancel_does_not_restock_again(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, refunds = [], []

    async def get_order(*_args, **_kwargs):
        return _order(order_status="CANCELLED")

    async def cancel(*_args, **_kwargs):
        raise AssertionError("already cancelled")

    async def restore(*_args, **_kwargs):
        restocked.append(True)

    async def refund(*_args, **_kwargs):
        refunds.append(True)

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "cancel_order", cancel)
    monkeypatch.setattr(ordering_service.inventory_service, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(ordering_service.promotion_service, "refund_promotion", refund)
    with pytest.raises(ValueError, match="Đã hủy"):
        asyncio.run(ordering_service.cancel_order_by_staff(
            object(), "7K3M9Q2X", "employee-key", "Hủy lần nữa",
        ))
    assert restocked == []
    assert refunds == []
