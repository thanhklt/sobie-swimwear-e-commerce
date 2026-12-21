"""Kiểm tra tiêu chí hủy đơn của Nhân viên (UC-22) qua services/cancellation và /portal/ordering/orders."""

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.modules.identity.facade import Role
from app.modules.ordering import errors
from app.modules.ordering.repository import orders as ordering_repository
from app.modules.ordering.services import cancellation as cancel_svc
from app.modules.ordering.services import customer_orders
from app.modules.promotion.services import discounts as promotion_service


def _sf(db=None):
    @asynccontextmanager
    async def factory():
        yield db if db is not None else object()

    return factory


def _patch_tx(monkeypatch):
    @asynccontextmanager
    async def passthrough(_db):
        yield _db

    monkeypatch.setattr(cancel_svc, "transaction", passthrough)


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

    monkeypatch.setattr(cancel_svc, "transaction", tracking)


def _order(**overrides):
    order = SimpleNamespace(
        order_key=uuid4(),
        order_code="7K3M9Q2X",
        order_status="CONFIRMED",
        order_payment_status="UNPAID",
        order_order_promotion_key=uuid4(),
        order_code_promotion_key=uuid4(),
        order_account_key=uuid4(),
        order_updated_date=datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
    )
    for key, value in overrides.items():
        setattr(order, key, value)
    return order


def _employee():
    return SimpleNamespace(account_key=uuid4(), role=Role.EMPLOYEE)


@contextmanager
def _client(monkeypatch, **methods):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.ordering.routers import portal_orders

    app.dependency_overrides[portal_orders._employee_auth] = lambda: SimpleNamespace(
        account_key="employee-key", role=Role.EMPLOYEE,
    )
    for name, value in methods.items():
        target = portal_orders.cancellation if name in {"cancel_order"} else portal_orders.staff_orders
        monkeypatch.setattr(target, name, value)
    try:
        yield TestClient(app, follow_redirects=False)
    finally:
        app.dependency_overrides.pop(portal_orders._employee_auth, None)


def _listing(seen=None):
    async def listing(_session_factory, **kwargs):
        if seen is not None:
            seen.append(kwargs)
        return {
            "orders": [], "total": 0, "page": 1, "page_size": 10, "page_count": 1,
            "range_from": 0, "range_to": 0, "pager_items": [], "prev_query": None, "next_query": None,
            "filters": {}, "statuses": (), "presets": (), "amount_presets": (), "payment_combos": (),
            "today_hcm": "2026-12-01", "base_query": "", "selected": kwargs.get("selected") or "",
        }

    return listing


def _wire_cancel(monkeypatch, order, lines, restocked, history, refunds):
    async def lock_order(_db, code, *, account_key=None):
        assert code == order.order_code
        return order

    async def stock_lines(_db, order_key):
        assert order_key == order.order_key
        return lines

    async def restore(_db, rows):
        restocked.extend(rows)
        return True

    def record(_db, **kwargs):
        history.append(kwargs)

    async def refund(_db, promo_key):
        refunds.append(promo_key)

    async def invalidate_list():
        return None

    async def invalidate_vouchers():
        return None

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    monkeypatch.setattr(cancel_svc.order_repository, "read_order_details_for_stock", stock_lines)
    monkeypatch.setattr(cancel_svc.order_repository, "create_a_order_status_history_for_cancellation", record)
    monkeypatch.setattr(cancel_svc.inventory_facade, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(promotion_service, "refund_promotion", refund)
    monkeypatch.setattr(cancel_svc.catalog_facade, "invalidate_product_list", invalidate_list)
    monkeypatch.setattr(cancel_svc.catalog_facade, "invalidate_home_vouchers", invalidate_vouchers)


# UC-22 AC-8: Nhân viên hủy đơn kèm lý do
def test_uc22_ac8_staff_cancel_restocks_records_reason_and_refunds(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, history, refunds = [], [], []
    order = _order()
    voucher = order.order_code_promotion_key
    lines = [(uuid4(), 1)]
    _wire_cancel(monkeypatch, order, lines, restocked, history, refunds)
    actor = _employee()
    asyncio.run(cancel_svc.cancel_order(_sf(), order.order_code, actor=actor, reason="Khách gọi điện đổi ý"))
    assert restocked == lines
    # services/cancellation chỉ hoàn một khuyến mãi (voucher ưu tiên hơn KM hóa đơn).
    assert refunds == [voucher]
    assert history == [{
        "order_key": order.order_key,
        "old_status": "CONFIRMED",
        "actor_key": actor.account_key,
        "source": "EMPLOYEE",
        "reason": "Khách gọi điện đổi ý",
    }]
    assert order.order_status == "CANCELLED"


# UC-22 AC-9: Bắt buộc nhập lý do
def test_uc22_ac9_blank_reason_does_not_cancel(monkeypatch):
    called = []

    async def lock_order(*_args, **_kwargs):
        called.append("lock")
        return _order(order_status="PENDING")

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    with pytest.raises(errors.CancellationReasonError, match="lý do hủy"):
        asyncio.run(cancel_svc.cancel_order(_sf(), "7K3M9Q2X", actor=_employee(), reason="   "))
    assert called == []


def test_uc22_ac9_reason_over_500_characters_is_rejected(monkeypatch):
    called = []

    async def lock_order(*_args, **_kwargs):
        called.append("lock")

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    with pytest.raises(errors.CancellationReasonError, match="500|lý do hủy"):
        asyncio.run(cancel_svc.cancel_order(_sf(), "7K3M9Q2X", actor=_employee(), reason="a" * 501))
    assert called == []


def test_uc22_ac9_blank_reason_is_shown_on_the_reason_field(monkeypatch):
    calls = []

    async def cancel(*_args, **_kwargs):
        calls.append(True)
        raise errors.CancellationReasonError("Vui lòng nhập lý do hủy.")

    async def detail(_session_factory, _code):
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

    seen = []
    with _client(
        monkeypatch, cancel_order=cancel, get_staff_order=detail, list_staff_orders=_listing(seen),
    ) as client:
        page = client.post(
            "/portal/ordering/orders/7K3M9Q2X/cancel",
            data={"reason": "   ", "next": "/portal/ordering/orders?status=PENDING&page=2"},
            headers={"Origin": "http://testserver"},
        )
    assert calls == [True]
    assert page.status_code == 422
    assert "Vui lòng nhập lý do hủy." in page.text
    assert 'name="reason"' in page.text
    assert 'data-open="1"' in page.text
    # Hộp thoại mở lại trên đúng danh sách đang lọc, đơn đang chọn vẫn ở khung chi tiết.
    assert seen[0]["status"] == "PENDING" and seen[0]["page"] == 2
    assert seen[0]["selected"] == "7K3M9Q2X"
    assert "Chi tiết đơn hàng" in page.text and "#7K3M9Q2X" in page.text


# UC-22 AC-10: Nhân viên hủy đơn "Chờ lấy hàng"
def test_uc22_ac10_awaiting_pickup_cancel_leaves_the_simulator(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, history, refunds, carrier_cancelled = [], [], [], []
    order = _order(
        order_status="AWAITING_PICKUP",
        order_order_promotion_key=None,
        order_code_promotion_key=None,
    )
    _wire_cancel(monkeypatch, order, [], restocked, history, refunds)
    monkeypatch.setattr(
        cancel_svc.shipping_facade,
        "notify_order_cancelled",
        lambda code: asyncio.sleep(0, result=carrier_cancelled.append(code)),
    )
    asyncio.run(cancel_svc.cancel_order(_sf(), order.order_code, actor=_employee(), reason="Hết bao bì"))
    assert history[0]["old_status"] == "AWAITING_PICKUP"
    assert order.order_status == "CANCELLED"
    assert carrier_cancelled == [order.order_code]


# UC-22 AC-11: Không hủy được sau khi vận chuyển đã nhận hàng
def test_uc22_ac11_shipping_order_rejects_direct_cancel(monkeypatch):
    _patch_tx(monkeypatch)
    restocked = []

    async def lock_order(*_args, **_kwargs):
        return _order(order_status="SHIPPING")

    async def restore(*_args, **_kwargs):
        restocked.append(True)

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    monkeypatch.setattr(cancel_svc.inventory_facade, "restore_failed_delivery_stock", restore)
    with pytest.raises(errors.CancellationError, match="Đang giao"):
        asyncio.run(cancel_svc.cancel_order(_sf(), "7K3M9Q2X", actor=_employee(), reason="Muộn"))
    assert restocked == []


def test_uc22_ac11_shipping_detail_has_no_cancel_button(monkeypatch):
    async def detail(_session_factory, _code):
        return {
            "order_code": "B6TQ2R5D", "order_status": "SHIPPING", "status_label": "Đang giao",
            "payment_label": "COD", "payment_status_label": "Chưa thanh toán",
            "customer_name": "A", "phone": "090", "email": "a@example.test", "address": "HCM",
            "created_label": "01/12/2026 10:00", "lines": [], "line_count": 0, "history": [],
            "subtotal": 1, "discount_amount": 0, "shipping_fee": 0, "total": 1,
            "has_invoice": False, "invoice_id": None,
            "paid_qr": False, "can_confirm": False, "can_cancel": False,
            "can_handoff": False, "can_view_invoice": False,
        }

    with _client(monkeypatch, get_staff_order=detail, list_staff_orders=_listing()) as client:
        response = client.get("/portal/ordering/orders?selected=B6TQ2R5D")
    assert response.status_code == 200
    panel = response.text.split("data-order-detail-scroll", 1)[1].split('<dialog id="list-cancel-dialog"', 1)[0]
    assert "#B6TQ2R5D" in panel
    assert "data-open-list-cancel" not in panel
    assert "Hủy đơn" not in panel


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

    monkeypatch.setattr(customer_orders.order_repository, "read_a_order_for_account", get_order)
    monkeypatch.setattr(customer_orders.order_repository, "read_order_details", details)
    monkeypatch.setattr(customer_orders.order_repository, "read_order_status_histories", history)
    monkeypatch.setattr(customer_orders, "get_cart_variants", variants)
    result = asyncio.run(customer_orders.get_customer_order(factory, "customer-a", "7K3M9Q2X"))
    assert result["status_label"] == "Đã hủy"
    assert "Nghi ngờ đơn ảo" not in str(result)


# UC-22 AC-13: Hủy thất bại phải rollback
def test_uc22_ac13_restock_failure_rolls_back(monkeypatch):
    outcomes = []
    _tracking_tx(monkeypatch, outcomes)
    refunds, history = [], []
    order = _order(order_status="PENDING")

    async def lock_order(*_args, **_kwargs):
        return order

    async def stock_lines(*_args, **_kwargs):
        return [(uuid4(), 2)]

    async def restore(*_args, **_kwargs):
        raise RuntimeError("restock failed")

    async def refund(*_args, **_kwargs):
        refunds.append(True)

    def record(*_args, **_kwargs):
        history.append(True)

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    monkeypatch.setattr(cancel_svc.order_repository, "read_order_details_for_stock", stock_lines)
    monkeypatch.setattr(cancel_svc.order_repository, "create_a_order_status_history_for_cancellation", record)
    monkeypatch.setattr(cancel_svc.inventory_facade, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(promotion_service, "refund_promotion", refund)
    with pytest.raises(RuntimeError, match="restock failed"):
        asyncio.run(cancel_svc.cancel_order(_sf(), order.order_code, actor=_employee(), reason="Lỗi kho"))
    assert outcomes == ["rollback"]
    assert refunds == []
    assert history == []


# UC-22 AC-14: Hủy lặp không hoàn dữ liệu lần hai
def test_uc22_ac14_repeat_cancel_does_not_restock_again(monkeypatch):
    _patch_tx(monkeypatch)
    restocked, refunds = [], []

    async def lock_order(*_args, **_kwargs):
        return _order(order_status="CANCELLED")

    async def restore(*_args, **_kwargs):
        restocked.append(True)

    async def refund(*_args, **_kwargs):
        refunds.append(True)

    monkeypatch.setattr(cancel_svc.order_repository, "read_a_order_for_update", lock_order)
    monkeypatch.setattr(cancel_svc.inventory_facade, "restore_failed_delivery_stock", restore)
    monkeypatch.setattr(promotion_service, "refund_promotion", refund)
    with pytest.raises(errors.CancellationError, match="Đã hủy"):
        asyncio.run(cancel_svc.cancel_order(_sf(), "7K3M9Q2X", actor=_employee(), reason="Hủy lần nữa"))
    assert restocked == []
    assert refunds == []
