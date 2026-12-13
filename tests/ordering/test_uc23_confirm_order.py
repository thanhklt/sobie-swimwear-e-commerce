"""Kiểm tra tiêu chí UC-23 ở tầng nghiệp vụ và trang nhân viên."""

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.exc import IntegrityError

from app.database.dependencies import get_session_factory
from app.modules.identity import facade as identity_facade
from app.modules.ordering import statuses
from app.modules.ordering.repository import _search
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as ordering_repository
from app.modules.ordering.services import cancellation, checkout
from app.modules.ordering.services import staff_orders as portal_service

_HCM = ZoneInfo("Asia/Ho_Chi_Minh")


def _sf(db):
    @asynccontextmanager
    async def factory():
        yield db

    return factory


def _patch_tx(monkeypatch):
    @asynccontextmanager
    async def passthrough(_db):
        yield _db

    monkeypatch.setattr(portal_service, "transaction", passthrough)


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

    monkeypatch.setattr(portal_service, "transaction", tracking)


class FakeDb:
    def __init__(self, rows=None, total=0):
        self.statements = []
        self.rows = rows or []
        self.total = total

    async def exec(self, statement, params=None):
        if hasattr(statement, "compile"):
            compiled = statement.compile(compile_kwargs={"literal_binds": False})
            sql = str(compiled)
            bind = {**dict(compiled.params), **(params or {})}
        else:
            sql = str(statement)
            bind = dict(params or {})
        self.statements.append((sql, bind))
        rows = self.rows if "ORDER BY" in sql.upper() else []
        total = self.total

        class Result:
            def mappings(_self):
                return _self

            def all(_self):
                return rows

            def first(_self):
                return total

            def one_or_none(_self):
                return None

        return Result()


def _list_params(db: FakeDb):
    return [params for sql, params in db.statements if "ORDER BY" in sql.upper()][-1]


def _bind_values(params):
    return set(params.values())


def _list_params_at(db: FakeDb, index: int):
    return [params for sql, params in db.statements if "ORDER BY" in sql.upper()][index]


def _pending(**overrides):
    order = {
        "order_key": "order-key",
        "order_code": "7K3M9Q2X",
        "order_status": "PENDING",
        "order_payment_status": "UNPAID",
        "payment_name": "COD",
        "order_order_promotion_key": None,
        "order_code_promotion_key": None,
        "order_account_key": "customer-key",
        "order_customer_name": "Nguyễn Văn A",
        "order_customer_phone_number": "0901234567",
        "order_customer_house_number": "1 Đường A",
        "order_customer_ward": "Phường B",
        "order_customer_city": "TP.HCM",
        "order_created_date": datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
        "order_total_price": 480_000,
        "order_discount_amount": 0,
        "order_shipping_fee": 30_000,
    }
    order.update(overrides)
    return order


def _view(**overrides):
    view = {
        "order_code": "7K3M9Q2X",
        "order_status": "PENDING",
        "status_label": "Chưa xử lý",
        "payment_name": "COD",
        "payment_label": "COD",
        "order_payment_status": "UNPAID",
        "payment_status_label": "Chưa thanh toán",
        "customer_name": "Nguyễn Văn A",
        "phone": "0901234567",
        "email": "a@example.test",
        "address": "1 Đường A, Phường B, TP.HCM",
        "created_label": "01/12/2026 10:00",
        "lines": [],
        "line_count": 0,
        "history": [],
        "subtotal": 450_000,
        "discount_amount": 0,
        "shipping_fee": 30_000,
        "total": 480_000,
        "has_invoice": False,
        "invoice_id": None,
        "paid_qr": False,
        "can_confirm": True,
        "can_cancel": True,
        "can_handoff": False,
        "can_view_invoice": False,
    }
    view.update(overrides)
    return view


def _empty_listing():
    async def listing(_session_factory, **kwargs):
        return {
            "orders": [], "total": 0, "page": 1, "page_size": 10, "page_count": 1,
            "range_from": 0, "range_to": 0, "pager_items": [], "prev_query": None, "next_query": None,
            "filters": {}, "statuses": (), "presets": (), "amount_presets": (), "payment_combos": (),
            "today_hcm": "2026-12-01", "base_query": "", "selected": kwargs.get("selected") or "",
        }

    return listing


@contextmanager
def _client(monkeypatch, **methods):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.identity.facade import Role
    from app.modules.ordering.routers import portal_orders

    app.dependency_overrides[portal_orders._employee_auth] = lambda: SimpleNamespace(
        account_key="employee-key", role=Role.EMPLOYEE,
    )
    for name, value in methods.items():
        monkeypatch.setattr(portal_orders.staff_orders, name, value)
    try:
        yield TestClient(app, follow_redirects=False)
    finally:
        app.dependency_overrides.pop(portal_orders._employee_auth, None)


# UC-23 AC-1: Xác nhận đơn COD
def test_uc23_ac1_confirm_cod_records_employee_and_stays_off_simulator(monkeypatch):
    _patch_tx(monkeypatch)
    history = []

    async def get_order(_db, code, *, for_update=False):
        assert code == "7K3M9Q2X" and for_update is True
        return _pending()

    async def confirm(_db, order_key):
        assert order_key == "order-key"
        return 1

    async def add_history(_db, **kwargs):
        history.append(kwargs)

    async def handoff(*_args, **_kwargs):
        raise AssertionError("confirmed order must not be handed to shipping")

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    monkeypatch.setattr(ordering_repository, "create_a_order_status_history", add_history)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_awaiting_pickup", handoff)
    assert asyncio.run(portal_service.confirm_order(_sf(object()), "7k3m9q2x", "employee-key")) == "CONFIRMED"
    assert history == [{
        "order_key": "order-key",
        "from_value": "PENDING",
        "to_value": "CONFIRMED",
        "source": "EMPLOYEE",
        "changed_by": "employee-key",
    }]


# UC-23 AC-2: Không có nút "Từ chối"
def test_uc23_ac2_detail_actions_are_confirm_and_cancel(monkeypatch):
    _patch_tx(monkeypatch)

    async def get_order(*_args, **_kwargs):
        return _pending()

    async def empty(*_args, **_kwargs):
        return []

    async def email(*_args, **_kwargs):
        return "a@example.test"

    async def no_invoice(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "read_order_details", empty)
    monkeypatch.setattr(ordering_repository, "read_order_status_histories", empty)
    monkeypatch.setattr(invoice_repository, "read_a_invoice_by_order_code", no_invoice)
    async def names(*_args, **_kwargs):
        return {}

    monkeypatch.setattr(identity_facade, "account_email", email)
    monkeypatch.setattr(identity_facade, "account_display_names", names)
    detail = asyncio.run(portal_service.get_staff_order(_sf(object()), "7K3M9Q2X"))
    assert detail["can_confirm"] is True
    assert detail["can_cancel"] is True
    assert detail["can_handoff"] is False
    assert detail["can_view_invoice"] is False
    assert detail["has_invoice"] is False
    assert detail["email"] == "a@example.test"
    assert detail["status_label"] == "Chưa xử lý"


def test_uc23_ac2_detail_page_has_no_reject_button(monkeypatch):
    async def detail(_db, _code):
        return _view()

    with _client(monkeypatch, get_staff_order=detail, list_staff_orders=_empty_listing()) as client:
        response = client.get("/portal/ordering/orders?selected=7K3M9Q2X")
    assert response.status_code == 200
    assert "Từ chối" not in response.text
    panel = response.text.split("data-order-detail-scroll", 1)[1].split('<dialog id="list-cancel-dialog"', 1)[0]
    assert ">Xác nhận<" in panel
    assert ">Hủy đơn<" in panel
    # Đơn PENDING không có nút bàn giao.
    assert "/handoff" not in panel
    assert "Bàn giao" not in panel


def test_uc23_ac2_old_detail_url_opens_the_main_sub_screen(monkeypatch):
    async def exists(_sf, code):
        return code == "7K3M9Q2X"

    with _client(monkeypatch, staff_order_exists=exists) as client:
        found = client.get("/portal/ordering/orders/7K3M9Q2X?notice=confirmed")
        missing = client.get("/portal/ordering/orders/ZZZZZZZZ")
    assert found.status_code == 303
    assert found.headers["location"] == "/portal/ordering/orders?selected=7K3M9Q2X&notice=confirmed"
    assert missing.status_code == 404


# UC-23 AC-3: Không xác nhận đơn QR chưa thanh toán
def test_uc23_ac3_unpaid_qr_is_rejected(monkeypatch):
    _patch_tx(monkeypatch)
    called = []

    async def get_order(*_args, **_kwargs):
        return _pending(payment_name="QR", order_payment_status="UNPAID")

    async def confirm(*_args, **_kwargs):
        called.append(True)
        return 1

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    with pytest.raises(ValueError, match="Đơn chưa được thanh toán"):
        asyncio.run(portal_service.confirm_order(_sf(object()), "7K3M9Q2X", "employee-key"))
    assert called == []


# UC-23 AC-4: Xác nhận đơn QR đã thanh toán
def test_uc23_ac4_paid_qr_can_be_confirmed(monkeypatch):
    _patch_tx(monkeypatch)
    confirmed = []

    async def get_order(*_args, **_kwargs):
        return _pending(payment_name="QR", order_payment_status="PAID")

    async def confirm(*_args, **_kwargs):
        confirmed.append(True)
        return 1

    async def add_history(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    monkeypatch.setattr(ordering_repository, "create_a_order_status_history", add_history)
    assert asyncio.run(portal_service.confirm_order(_sf(object()), "7K3M9Q2X", "employee-key")) == "CONFIRMED"
    assert confirmed == [True]


# UC-23 AC-5: Đơn đã bị khách hủy
def test_uc23_ac5_cancelled_order_cannot_be_confirmed(monkeypatch):
    _patch_tx(monkeypatch)
    called = []

    async def get_order(*_args, **_kwargs):
        return _pending(order_status="CANCELLED")

    async def confirm(*_args, **_kwargs):
        called.append(True)
        return 1

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    with pytest.raises(ValueError, match="Đã hủy"):
        asyncio.run(portal_service.confirm_order(_sf(object()), "7K3M9Q2X", "employee-key"))
    assert called == []


# UC-23 AC-6: Lọc danh sách theo trạng thái
def test_uc23_ac6_status_filter_is_applied_on_the_server(monkeypatch):
    _patch_tx(monkeypatch)
    row = {
        "order_code": "7K3M9Q2X",
        "order_customer_name": "Nguyễn Văn A",
        "order_customer_phone_number": "0901234567",
        "order_created_date": datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
        "order_total_price": 480_000,
        "payment_name": "COD",
        "order_status": "PENDING",
        "order_payment_status": "UNPAID",
    }
    db = FakeDb(rows=[row], total=3)
    page = asyncio.run(portal_service.list_staff_orders(_sf(db), status="PENDING"))
    params = _list_params(db)
    values = _bind_values(params)
    assert "PENDING" in values
    assert portal_service.STAFF_PAGE_SIZE in values
    assert 0 in values
    sql = db.statements[-1][0].lower()
    assert "order_status" in sql
    assert [order["order_code"] for order in page["orders"]] == ["7K3M9Q2X"]
    assert page["orders"][0]["status_label"] == "Chưa xử lý"
    assert page["total"] == 3


# UC-23 AC-7: Không trừ tồn kho lần hai
def test_uc23_ac7_confirm_does_not_touch_stock(monkeypatch):
    _patch_tx(monkeypatch)
    stock_calls = []

    async def get_order(*_args, **_kwargs):
        return _pending()

    async def confirm(*_args, **_kwargs):
        return 1

    async def add_history(*_args, **_kwargs):
        return None

    async def stock(*_args, **_kwargs):
        stock_calls.append(True)

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    monkeypatch.setattr(ordering_repository, "create_a_order_status_history", add_history)
    monkeypatch.setattr(checkout.catalog_facade, "deduct_stock", stock)
    monkeypatch.setattr(cancellation.inventory_facade, "restore_failed_delivery_stock", stock)
    asyncio.run(portal_service.confirm_order(_sf(object()), "7K3M9Q2X", "employee-key"))
    assert stock_calls == []


# UC-23 AC-8: Xác nhận thất bại phải rollback
def test_uc23_ac8_history_failure_rolls_back_and_shows_error(monkeypatch):
    from app.main import app

    outcomes = []
    _tracking_tx(monkeypatch, outcomes)
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: _sf(object()))

    async def get_order(*_args, **_kwargs):
        return _pending()

    async def confirm(*_args, **_kwargs):
        return 1

    async def add_history(*_args, **_kwargs):
        raise IntegrityError("INSERT order_status_history", {}, ValueError("history failed"))

    async def detail(*_args):
        return None

    monkeypatch.setattr(ordering_repository, "read_a_order_by_code", get_order)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_confirmed", confirm)
    monkeypatch.setattr(ordering_repository, "create_a_order_status_history", add_history)
    with _client(monkeypatch, list_staff_orders=_empty_listing(), get_staff_order=detail) as client:
        response = client.post(
            "/portal/ordering/orders/7K3M9Q2X/confirm",
            headers={"Origin": "http://testserver"},
            data={"next": "/portal/ordering/orders?status=PENDING&page=2"},
        )
        assert response.status_code == 303
        location = response.headers["location"]
        assert location == "/portal/ordering/orders?status=PENDING&page=2&selected=7K3M9Q2X&error=confirm_failed"
        assert "Xác nhận không thành công." in client.get(location).text
    assert outcomes == ["rollback"]


# UC-40 AC-1: Bàn giao từ khung chi tiết đơn
def test_uc40_ac1_handoff_from_selected_order(monkeypatch):
    from app.main import app

    db = object()
    calls = []

    @asynccontextmanager
    async def transaction(session):
        yield session

    async def handoff(session, code, employee_key):
        calls.append((session, code, employee_key))
        return "order-key"

    async def detail(_session_factory, _code):
        status = "AWAITING_PICKUP" if calls else "CONFIRMED"
        return _view(
            order_status=status,
            status_label=statuses.ORDER_STATUS_LABELS[status],
            **portal_service._staff_actions(status),
        )

    pushed = []

    async def push_handoff(code):
        pushed.append(code)

    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: _sf(db))
    monkeypatch.setattr(portal_service, "transaction", transaction)
    monkeypatch.setattr(ordering_repository, "update_a_order_to_awaiting_pickup", handoff)
    monkeypatch.setattr(portal_service.shipping_facade, "notify_order_handed_off", push_handoff)

    selection = "/portal/ordering/orders?status=CONFIRMED&page=2&selected=7K3M9Q2X"
    handoff_url = "/portal/ordering/orders/7K3M9Q2X/handoff"
    with _client(monkeypatch, list_staff_orders=_empty_listing(), get_staff_order=detail) as client:
        before = client.get(selection)
        assert before.status_code == 200
        assert f'action="{handoff_url}"' in before.text

        response = client.post(
            handoff_url, headers={"Origin": "http://testserver"}, data={"next": selection},
        )
        assert response.status_code == 303
        assert response.headers["location"] == f"{selection}&notice=handed_off"

        after = client.get(response.headers["location"])
        assert "Đã bàn giao vận chuyển." in after.text
        assert f'action="{handoff_url}"' not in after.text
    assert calls == [(db, "7K3M9Q2X", "employee-key")]


# UC-23 AC-9: Partial match mã đơn, không phân biệt hoa thường, hỗ trợ #
def test_uc23_ac9_search_strips_hash_and_uses_ilike(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(portal_service.list_staff_orders(_sf(db), q="  #7k3m  "))
    params = _list_params(db)
    sql = db.statements[-1][0]
    assert "%7k3m%" in _bind_values(params)
    assert "LIKE" in sql.upper()
    assert "translate(lower(" in sql.lower()
    assert "order_code" in sql.lower()


# UC-23 AC-10: Tìm theo tên khách hoặc SĐT (OR)
def test_uc23_ac10_search_matches_name_or_phone(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(portal_service.list_staff_orders(_sf(db), q="Nguyễn"))
    asyncio.run(portal_service.list_staff_orders(_sf(db), q="090123"))
    patterns = [
        next(v for v in _list_params_at(db, index).values() if isinstance(v, str) and v.startswith("%"))
        for index in (0, 1)
    ]
    assert patterns == ["%nguyen%", "%090123%"]
    sql = db.statements[-1][0]
    assert "translate(lower(" in sql.lower()
    assert "order_customer_name" in sql.lower()
    assert "order_customer_phone_number" in sql.lower()
    assert " OR " in sql.upper()


def test_uc23_ac10_search_phone_ignores_spaces_and_dashes(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(portal_service.list_staff_orders(_sf(db), q="0900 000 003"))
    params = _list_params(db)
    sql = db.statements[-1][0]
    values = _bind_values(params)
    assert "%0900 000 003%" in values
    assert "%0900000003%" in values
    assert "regexp_replace" in sql.lower()
    assert "order_customer_phone_number" in sql.lower()


# UC-23 AC-11: AND giữa tìm kiếm, trạng thái và thời gian
def test_uc23_ac11_search_status_and_time_combine(monkeypatch):
    _patch_tx(monkeypatch)
    fixed = datetime(2026, 12, 1, 15, 0, tzinfo=_HCM)
    monkeypatch.setattr(portal_service, "_staff_now", lambda: fixed)
    db = FakeDb()
    asyncio.run(portal_service.list_staff_orders(
        _sf(db), status="PENDING", preset="last_7", q="7K3",
    ))
    params = _list_params(db)
    values = _bind_values(params)
    assert "PENDING" in values
    assert "%7k3%" in values
    assert datetime(2026, 11, 25, 0, 0, tzinfo=_HCM) in values
    assert datetime(2026, 12, 2, 0, 0, tzinfo=_HCM) in values
    sql = db.statements[-1][0]
    assert "order_status" in sql.lower()
    assert "order_created_date" in sql.lower()
    assert "LIKE" in sql.upper()
    assert " AND " in sql.upper()


# UC-23 AC-12: Lọc thời gian theo Asia/Ho_Chi_Minh, gồm cả ngày kết thúc
def test_uc23_ac12_custom_range_includes_the_whole_end_day(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    day = date(2026, 12, 1)
    asyncio.run(portal_service.list_staff_orders(_sf(db), preset="custom", date_from=day, date_to=day))
    params = _list_params(db)
    values = list(_bind_values(params))
    start = next(v for v in values if v == datetime(2026, 12, 1, 0, 0, tzinfo=_HCM))
    end = next(v for v in values if v == datetime(2026, 12, 2, 0, 0, tzinfo=_HCM))
    assert start == datetime(2026, 12, 1, 0, 0, tzinfo=_HCM)
    assert end == datetime(2026, 12, 2, 0, 0, tzinfo=_HCM)
    inside = datetime(2026, 12, 1, 16, 30, tzinfo=UTC)
    opening = datetime(2026, 11, 30, 17, 0, tzinfo=UTC)
    next_day = datetime(2026, 12, 1, 17, 0, tzinfo=UTC)
    assert start <= opening < end
    assert start <= inside < end
    assert not (start <= next_day < end)
    sql = db.statements[-1][0].lower()
    assert "order_created_date" in sql
    assert ">=" in sql
    assert "<" in sql


# UC-23 AC-13: Reset trang 1 khi đổi bộ lọc
def test_uc23_ac13_filter_form_does_not_keep_the_current_page(monkeypatch):
    seen = []

    async def listing(_db, **kwargs):
        seen.append(kwargs["page"])
        return {
            "orders": [],
            "total": 0,
            "page": kwargs["page"],
            "page_size": 20,
            "page_count": 1,
            "filters": {"status": "", "preset": "all", "date_from": "", "date_to": "", "q": kwargs.get("q") or ""},
            "statuses": (),
            "presets": (("all", "Tất cả thời gian"),),
            "prev_query": "page=1" if kwargs["page"] > 1 else None,
            "next_query": None,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        response = client.get("/portal/ordering/orders?page=2")
    assert response.status_code == 200
    assert seen == [2]
    form = response.text.split('id="staff-order-filters"', 1)[1].split("</form>", 1)[0]
    assert 'name="page"' not in form
    assert 'name="q"' in form
    assert 'name="status"' in form
    assert 'name="preset"' in form


# UC-23 AC-14: Không có kết quả
def test_uc23_ac14_empty_result_shows_the_empty_message(monkeypatch):
    async def listing(_db, **_kwargs):
        return {
            "orders": [],
            "total": 0,
            "page": 1,
            "page_size": 20,
            "page_count": 1,
            "range_from": 0,
            "range_to": 0,
            "pager_items": [],
            "filters": {
                "status": "PENDING", "preset": "all", "date_from": "", "date_to": "", "q": "zzzz",
                "amount_preset": "all", "amount_from": "", "amount_to": "",
                "payment_method": "", "payment_status": "", "payment_combo": "all",
            },
            "statuses": (("PENDING", "Chưa xử lý"),),
            "presets": (("all", "Tất cả thời gian"),),
            "amount_presets": portal_service.STAFF_INVOICE_AMOUNT_PRESETS,
            "payment_combos": portal_service.STAFF_PAYMENT_COMBOS,
            "prev_query": None,
            "next_query": None,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        response = client.get("/portal/ordering/orders")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "Không tìm thấy đơn hàng phù hợp" in response.text
    assert "Quản lý đơn hàng" in response.text
    assert "Danh sách hóa đơn" not in response.text


# UC-23 Notes: tìm kiếm HTMX partial — không reload full page, giữ form/ô tìm
def test_uc23_search_htmx_returns_results_fragment_only(monkeypatch):
    async def listing(_db, **_kwargs):
        return {
            "orders": [],
            "total": 0,
            "page": 1,
            "page_size": 20,
            "page_count": 1,
            "range_from": 0,
            "range_to": 0,
            "pager_items": [],
            "filters": {
                "status": "", "preset": "all", "date_from": "", "date_to": "", "q": "7k",
                "amount_preset": "all", "amount_from": "", "amount_to": "",
                "payment_method": "", "payment_status": "", "payment_combo": "all",
            },
            "statuses": (),
            "presets": (("all", "Tất cả thời gian"),),
            "amount_presets": portal_service.STAFF_INVOICE_AMOUNT_PRESETS,
            "payment_combos": portal_service.STAFF_PAYMENT_COMBOS,
            "prev_query": None,
            "next_query": None,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        full = client.get("/portal/ordering/orders")
        partial = client.get(
            "/portal/ordering/orders?q=7k",
            headers={"HX-Request": "true"},
        )
    assert full.status_code == 200
    assert 'id="staff-order-q"' in full.text
    assert "input changed delay:300ms from:#staff-order-q" in full.text
    assert "input changed delay:300ms from:[data-amount-input]" in full.text
    assert partial.status_code == 200
    assert partial.headers["cache-control"] == "no-store"
    assert "Không tìm thấy đơn hàng phù hợp" in partial.text
    assert 'id="staff-order-q"' not in partial.text
    assert "SOBIE" not in partial.text


# UC-23 AC-16: Không phân biệt dấu tiếng Việt trên tên khách
def test_uc23_ac16_search_ignores_vietnamese_diacritics(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    for q in ("Nguyễn Thái Thùy", "Nguyễn Thái Thuỳ", "thuy", "Dương"):
        asyncio.run(portal_service.list_staff_orders(_sf(db), q=q))
    patterns = [
        next(v for v in params.values() if isinstance(v, str) and v.startswith("%"))
        for _sql, params in db.statements
        if "ORDER BY" in _sql.upper()
    ][-4:]
    assert patterns == [
        "%nguyen thai thuy%",
        "%nguyen thai thuy%",
        "%thuy%",
        "%duong%",
    ]
    sql = db.statements[-1][0].lower()
    assert "translate(lower(" in sql
    assert "order_customer_name" in sql
    assert _search._fold_vi("Nguyễn Thái Thuỳ Dương") == "nguyen thai thuy duong"
    assert _search._fold_vi("Nguyễn Thái Thùy") == "nguyen thai thuy"


# UC-23 AC-15: Sắp xếp mặc định theo created_at giảm dần
def test_uc23_ac15_orders_stay_in_repository_newest_first_order(monkeypatch):
    _patch_tx(monkeypatch)
    older = datetime(2026, 11, 1, 0, 0, tzinfo=UTC)
    newer = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)

    def row(code, created):
        return {
            "order_code": code,
            "order_customer_name": "Khách",
            "order_customer_phone_number": "0900000000",
            "order_created_date": created,
            "order_total_price": 100_000,
            "payment_name": "COD",
            "order_status": "CONFIRMED",
            "order_payment_status": "UNPAID",
        }

    db = FakeDb(rows=[row("NEWEST01", newer), row("OLDEST01", older)], total=2)
    page = asyncio.run(portal_service.list_staff_orders(_sf(db)))
    assert [order["order_code"] for order in page["orders"]] == ["NEWEST01", "OLDEST01"]
    sort_sql = db.statements[-1][0].upper()
    assert "ORDER BY" in sort_sql
    assert "ORDER_CREATED_DATE" in sort_sql
    assert "DESC" in sort_sql


# UC-23 AC-17: Lọc theo tổng thanh toán đơn (order_total_price)
def test_uc23_ac17_amount_filter_uses_order_total_price(monkeypatch):
    _patch_tx(monkeypatch)
    rows = [
        {
            "order_code": "A1200000",
            "order_customer_name": "Khách",
            "order_customer_phone_number": "0900000001",
            "order_created_date": datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
            "order_total_price": 1_200_000,
            "payment_name": "COD",
            "order_status": "PENDING",
            "order_payment_status": "UNPAID",
        },
    ]
    db = FakeDb(rows=rows, total=1)
    page = asyncio.run(portal_service.list_staff_orders(_sf(db), amount_preset="from_1m"))
    params = _list_params(db)
    values = _bind_values(params)
    assert 1_000_000 in values
    assert 2_000_000 in values
    sql = db.statements[-1][0].lower()
    assert "order_total_price" in sql
    assert ">=" in sql
    assert "<" in sql
    assert [order["order_code"] for order in page["orders"]] == ["A1200000"]
    assert page["filters"]["amount_preset"] == "from_1m"

    from sqlmodel import select
    from app.modules.ordering import models as ordering_models

    filters = ordering_repository._staff_filters(
        status=None, created_from=None, created_to=None, q=None,
        amount_min=1_000_000, amount_max=2_000_000, amount_max_exclusive=True,
    )
    compiled = select(ordering_models.Order).where(*filters).compile(
        compile_kwargs={"literal_binds": False},
    )
    where_sql = str(compiled).lower()
    assert "order_total_price" in where_sql
    assert 1_000_000 in compiled.params.values()
    assert 2_000_000 in compiled.params.values()

    empty = {
        "orders": [], "total": 0, "page": 1, "page_size": 20, "page_count": 1,
        "filters": {
            "status": "", "preset": "all", "date_from": "", "date_to": "", "q": "",
            "amount_preset": "all", "amount_from": "", "amount_to": "",
            "payment_method": "", "payment_status": "", "payment_combo": "all",
        },
        "statuses": tuple(statuses.ORDER_STATUS_LABELS.items()),
        "presets": portal_service.STAFF_TIME_PRESETS,
        "amount_presets": portal_service.STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": portal_service.STAFF_PAYMENT_COMBOS,
        "prev_query": None, "next_query": None,
    }
    calls = []

    async def tracking(_db, **kwargs):
        calls.append(kwargs)
        return empty

    with _client(monkeypatch, list_staff_orders=tracking) as client:
        bad = client.get(
            "/portal/ordering/orders"
            "?amount_preset=custom&amount_from=200000&amount_to=100000"
        )
        page_html = client.get("/portal/ordering/orders")
        combined = client.get(
            "/portal/ordering/orders"
            "?status=PENDING&amount_preset=from_1m&q=7K3"
        )
    assert bad.status_code == 200
    assert "Giá trị từ không được lớn hơn giá trị đến" in bad.text
    assert len(calls) == 2
    assert page_html.status_code == 200
    assert 'name="amount_preset"' in page_html.text
    assert "Tổng thanh toán" in page_html.text
    assert 'class="filters-primary"' in page_html.text
    assert 'data-filters-custom' in page_html.text
    assert 'hidden' in page_html.text
    assert 'placeholder="VD: 500.000"' in page_html.text
    assert 'placeholder="DD/MM/YYYY"' in page_html.text
    assert "ordering-staff-filters.js" in page_html.text
    assert calls[-1]["amount_preset"] == "from_1m"
    assert calls[-1]["status"] == "PENDING"
    assert calls[-1]["q"] == "7K3"
    assert combined.status_code == 200


def test_uc23_ac19_custom_date_rejects_future_and_reversed(monkeypatch):
    from datetime import timedelta
    from app.modules.ordering import schemas as ordering_schemas

    today = ordering_schemas._today_hcm()
    future = today + timedelta(days=1)
    with pytest.raises(ValueError, match="Không được chọn ngày trong tương lai"):
        ordering_schemas.StaffOrdersQuery.model_validate({
            "preset": "custom",
            "date_from": today.isoformat(),
            "date_to": future.isoformat(),
        })
    with pytest.raises(ValueError, match="Từ ngày không được lớn hơn Đến ngày"):
        ordering_schemas.StaffOrdersQuery.model_validate({
            "preset": "custom",
            "date_from": today.isoformat(),
            "date_to": (today - timedelta(days=1)).isoformat(),
        })


def test_uc23_ac18_ignores_leftover_custom_params_when_not_custom(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    page = asyncio.run(portal_service.list_staff_orders(
        _sf(db),
        preset="all",
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
        amount_preset="all",
        amount_from=1,
        amount_to=2,
    ))
    params = _list_params(db)
    values = _bind_values(params)
    assert 1 not in values and 2 not in values
    assert not any(
        isinstance(v, datetime) and v.tzinfo == _HCM
        for v in values
    )
    assert page["filters"]["date_from"] == ""
    assert page["filters"]["amount_from"] == ""

    query = __import__("app.modules.ordering.schemas", fromlist=["schemas"]).StaffOrdersQuery.model_validate({
        "preset": "last_7",
        "date_from": "2026-01-01",
        "date_to": "2026-01-02",
        "amount_preset": "from_1m",
        "amount_from": "100",
        "amount_to": "50",
    })
    assert query.date_from is None and query.date_to is None
    assert query.amount_from is None and query.amount_to is None


# UC-23 AC-22: Backend lọc payment_method; service vẫn nhận payment_status nội bộ nếu gọi trực tiếp.
def test_uc23_ac22_payment_combo_filters_method_and_status(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb(rows=[], total=0)
    asyncio.run(portal_service.list_staff_orders(
        _sf(db), payment_method="QR", payment_status="PAID",
    ))
    params = _list_params(db)
    values = _bind_values(params)
    assert "QR" in values
    assert "PAID" in values
    sql = db.statements[-1][0].lower()
    assert "payment_name" in sql
    assert "order_payment_status" in sql

    page = asyncio.run(portal_service.list_staff_orders(_sf(db), payment_method="COD"))
    assert page["filters"]["payment_method"] == "COD"
    assert "payment_status" not in page["filters"]
    list_params = [p for _sql, p in db.statements if "ORDER BY" in _sql.upper()][-1]
    assert "COD" in _bind_values(list_params)
    assert "PAID" not in _bind_values(list_params)


# UC-23 AC-23: Phương thức TT AND với lọc khác; URL sót payment_status bị bỏ qua.
def test_uc23_ac23_payment_and_with_other_filters_and_ui(monkeypatch):
    _patch_tx(monkeypatch)
    fixed = datetime(2026, 12, 1, 15, 0, tzinfo=_HCM)
    monkeypatch.setattr(portal_service, "_staff_now", lambda: fixed)
    db = FakeDb()
    asyncio.run(portal_service.list_staff_orders(
        _sf(db), status="PENDING", preset="last_7",
        payment_method="QR", payment_status="PAID", q="7K3",
    ))
    params = _list_params(db)
    values = _bind_values(params)
    assert "PENDING" in values
    assert "QR" in values
    assert "PAID" in values
    assert "%7k3%" in values
    assert any(isinstance(v, datetime) for v in values)

    empty = {
        "orders": [], "total": 0, "page": 1, "page_size": 20, "page_count": 1,
        "filters": {
            "status": "", "preset": "all", "date_from": "", "date_to": "", "q": "",
            "amount_preset": "all", "amount_from": "", "amount_to": "",
            "payment_method": "",
        },
        "statuses": tuple(statuses.ORDER_STATUS_LABELS.items()),
        "presets": portal_service.STAFF_TIME_PRESETS,
        "amount_presets": portal_service.STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": portal_service.STAFF_PAYMENT_COMBOS,
        "prev_query": None, "next_query": None,
    }
    calls = []

    async def tracking(_db, **kwargs):
        calls.append(kwargs)
        return empty

    with _client(monkeypatch, list_staff_orders=tracking) as client:
        page = client.get("/portal/ordering/orders")
        filtered = client.get(
            "/portal/ordering/orders"
            "?status=PENDING&payment_method=QR&payment_status=PAID&preset=last_7"
        )
        cod_only = client.get("/portal/ordering/orders?payment_method=COD")
    assert page.status_code == 200
    assert "Phương thức thanh toán" in page.text
    assert ">PTTT</option>" in page.text
    assert 'name="payment_method"' in page.text
    assert "QR CODE" in page.text
    assert 'name="payment_status"' not in page.text
    assert "Trạng thái thanh toán" not in page.text
    assert filtered.status_code == 200
    assert calls[-2]["payment_method"] == "QR"
    assert calls[-2].get("payment_status") in (None, "")
    assert calls[-2]["status"] == "PENDING"
    assert calls[-1]["payment_method"] == "COD"
    assert calls[-1].get("payment_status") in (None, "")


# UC-23 AC-24: main–sub — danh sách 5 cột bên trái, chi tiết đơn đang chọn bên phải
def test_uc23_ac24_order_row_splits_date_and_time(monkeypatch):
    _patch_tx(monkeypatch)
    row = {
        "order_code": "7K3M9Q2X",
        "order_customer_name": "Nguyễn Văn A",
        "order_customer_phone_number": "0901234567",
        "order_created_date": datetime(2026, 12, 1, 3, 0, tzinfo=UTC),
        "order_total_price": 480_000,
        "payment_name": "COD",
        "order_status": "PENDING",
        "order_payment_status": "UNPAID",
    }
    db = FakeDb(rows=[row], total=1)
    page = asyncio.run(portal_service.list_staff_orders(_sf(db)))
    order = page["orders"][0]
    assert order["created_date_label"] == "01/12/2026"
    assert order["created_time_label"] == "10:00"
    assert order["created_label"] == "01/12/2026 10:00"
    assert order["can_confirm"] is True
    assert order["can_cancel"] is True
    assert order["payment_label"] == "COD"
    # Không có đơn chỉ định thì chọn đơn đầu trang.
    assert page["selected"] == "7K3M9Q2X"
    assert page["page_size"] == 10

    async def listing(_db, **_kwargs):
        return {
            **page,
            "payment_combos": portal_service.STAFF_PAYMENT_COMBOS,
        }

    opened = []

    async def detail(_db, code):
        opened.append(code)
        return _view(order_code=code)

    with _client(monkeypatch, list_staff_orders=listing, get_staff_order=detail) as client:
        html = client.get("/portal/ordering/orders")
    assert html.status_code == 200
    assert opened == ["7K3M9Q2X"]
    head = html.text.split('class="order-list-table"', 1)[1].split("</thead>", 1)[0]
    assert head.count("<th ") == 5
    for title in ("Mã đơn / Ngày đặt", "Khách hàng", "Tổng tiền", "Trạng thái", "PTTT"):
        assert title in head
    assert "Thao tác" not in head
    row = html.text.split('data-order-code="7K3M9Q2X"', 1)[1].split("</tr>", 1)[0]
    assert "01/12/2026" in row and "10:00" not in row
    assert "0901234567" in row
    assert "selected=7K3M9Q2X" in html.text
    assert 'class="order-row is-selected"' in html.text
    assert "Hiển thị 1–1 / 1 đơn" in html.text
    panel = html.text.split("data-order-detail-scroll", 1)[1].split('<dialog id="list-cancel-dialog"', 1)[0]
    assert "Chi tiết đơn hàng" in panel and "#7K3M9Q2X" in panel
    assert "btn-confirm" in panel and "btn-cancel" in panel
    assert "Danh sách hóa đơn" not in html.text
