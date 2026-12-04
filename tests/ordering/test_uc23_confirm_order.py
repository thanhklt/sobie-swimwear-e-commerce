"""Kiểm tra tiêu chí UC-23 ở tầng nghiệp vụ và trang nhân viên."""

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from app.modules.ordering import repository as ordering_repository
from app.modules.ordering import service as ordering_service

_HCM = ZoneInfo("Asia/Ho_Chi_Minh")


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


class FakeDb:
    def __init__(self, rows=None, total=0):
        self.statements = []
        self.rows = rows or []
        self.total = total

    async def exec(self, statement, params=None):
        sql = str(statement)
        self.statements.append((sql, dict(params or {})))
        rows = self.rows if "ORDER BY" in sql else []
        total = self.total

        class Result:
            def mappings(_self):
                return _self

            def all(_self):
                return rows

            def first(_self):
                return (total,)

            def one_or_none(_self):
                return None

        return Result()


def _list_params(db: FakeDb):
    return [params for sql, params in db.statements if "ORDER BY" in sql][-1]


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

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    monkeypatch.setattr(ordering_service.repository, "handoff_order", handoff)
    assert asyncio.run(ordering_service.confirm_order(object(), "7k3m9q2x", "employee-key")) == "CONFIRMED"
    assert history == [{
        "order_key": "order-key",
        "from_value": "PENDING",
        "to_value": "CONFIRMED",
        "source": "EMPLOYEE",
        "changed_by": "employee-key",
    }]
    assert "CANCELLED" not in inspect.getsource(ordering_repository.shipping_orders)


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

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "list_order_details", empty)
    monkeypatch.setattr(ordering_service.repository, "list_status_history", empty)
    monkeypatch.setattr(ordering_service.repository, "get_invoice_by_order_code", no_invoice)
    monkeypatch.setattr(ordering_service.identity_service, "account_email", email)
    detail = asyncio.run(ordering_service.get_staff_order(object(), "7K3M9Q2X"))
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

    with _client(monkeypatch, get_staff_order=detail) as client:
        response = client.get("/api/v1/ordering/staff/orders/7K3M9Q2X")
    assert response.status_code == 200
    assert "Từ chối" not in response.text
    assert ">Xác nhận<" in response.text
    assert ">Hủy đơn<" in response.text
    assert "Bàn giao vận chuyển" not in response.text
    assert "Xem hóa đơn" not in response.text


# UC-23 AC-3: Không xác nhận đơn QR chưa thanh toán
def test_uc23_ac3_unpaid_qr_is_rejected(monkeypatch):
    _patch_tx(monkeypatch)
    called = []

    async def get_order(*_args, **_kwargs):
        return _pending(payment_name="QR", order_payment_status="UNPAID")

    async def confirm(*_args, **_kwargs):
        called.append(True)
        return 1

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    with pytest.raises(ValueError, match="Đơn chưa được thanh toán"):
        asyncio.run(ordering_service.confirm_order(object(), "7K3M9Q2X", "employee-key"))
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

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    assert asyncio.run(ordering_service.confirm_order(object(), "7K3M9Q2X", "employee-key")) == "CONFIRMED"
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

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    with pytest.raises(ValueError, match="Đã hủy"):
        asyncio.run(ordering_service.confirm_order(object(), "7K3M9Q2X", "employee-key"))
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
    page = asyncio.run(ordering_service.list_staff_orders(db, status="PENDING"))
    params = _list_params(db)
    assert params["status"] == "PENDING"
    assert params["limit"] == 20
    assert params["offset"] == 0
    assert "o.order_status = :status" in db.statements[-1][0]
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

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    monkeypatch.setattr(ordering_service.inventory_service, "deduct_stock", stock)
    monkeypatch.setattr(ordering_service.inventory_service, "restore_failed_delivery_stock", stock)
    asyncio.run(ordering_service.confirm_order(object(), "7K3M9Q2X", "employee-key"))
    assert stock_calls == []


# UC-23 AC-8: Xác nhận thất bại phải rollback
def test_uc23_ac8_history_failure_rolls_back(monkeypatch):
    outcomes = []
    _tracking_tx(monkeypatch, outcomes)

    async def get_order(*_args, **_kwargs):
        return _pending()

    async def confirm(*_args, **_kwargs):
        return 1

    async def add_history(*_args, **_kwargs):
        raise RuntimeError("history failed")

    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", get_order)
    monkeypatch.setattr(ordering_service.repository, "confirm_order", confirm)
    monkeypatch.setattr(ordering_service.repository, "add_status_history", add_history)
    with pytest.raises(RuntimeError, match="history failed"):
        asyncio.run(ordering_service.confirm_order(object(), "7K3M9Q2X", "employee-key"))
    assert outcomes == ["rollback"]


# UC-23 AC-9: Partial match mã đơn, không phân biệt hoa thường, hỗ trợ #
def test_uc23_ac9_search_strips_hash_and_uses_ilike(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(ordering_service.list_staff_orders(db, q="  #7k3m  "))
    params = _list_params(db)
    sql = db.statements[-1][0]
    assert params["q"] == "%7k3m%"
    assert "ILIKE :q" in sql
    assert "translate(lower(o.order_code)" in sql


# UC-23 AC-10: Tìm theo tên khách hoặc SĐT (OR)
def test_uc23_ac10_search_matches_name_or_phone(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(ordering_service.list_staff_orders(db, q="Nguyễn"))
    asyncio.run(ordering_service.list_staff_orders(db, q="090123"))
    patterns = [_list_params_at(db, index)["q"] for index in (0, 1)]
    assert patterns == ["%nguyen%", "%090123%"]
    sql = db.statements[-1][0]
    assert "translate(lower(o.order_customer_name)" in sql
    assert "translate(lower(o.order_customer_phone_number)" in sql
    assert " OR " in sql


def test_uc23_ac10_search_phone_ignores_spaces_and_dashes(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(ordering_service.list_staff_orders(db, q="0900 000 003"))
    params = _list_params(db)
    sql = db.statements[-1][0]
    assert params["q"] == "%0900 000 003%"
    assert params["q_phone"] == "%0900000003%"
    assert "regexp_replace(o.order_customer_phone_number" in sql


def _list_params_at(db: FakeDb, index: int):
    return [params for _sql, params in db.statements if "limit" in params][index]


# UC-23 AC-11: AND giữa tìm kiếm, trạng thái và thời gian
def test_uc23_ac11_search_status_and_time_combine(monkeypatch):
    _patch_tx(monkeypatch)
    fixed = datetime(2026, 12, 1, 15, 0, tzinfo=_HCM)
    monkeypatch.setattr(ordering_service, "_staff_now", lambda: fixed)
    db = FakeDb()
    asyncio.run(ordering_service.list_staff_orders(
        db, status="PENDING", preset="last_7", q="7K3",
    ))
    params = _list_params(db)
    assert params["status"] == "PENDING"
    assert params["q"] == "%7k3%"
    assert params["created_from"] == datetime(2026, 11, 25, 0, 0, tzinfo=_HCM)
    assert params["created_to"] == datetime(2026, 12, 2, 0, 0, tzinfo=_HCM)
    sql = db.statements[-1][0]
    assert "o.order_status = :status" in sql
    assert "o.order_created_date >= :created_from" in sql
    assert "ILIKE :q" in sql
    assert " AND " in sql


# UC-23 AC-12: Lọc thời gian theo Asia/Ho_Chi_Minh, gồm cả ngày kết thúc
def test_uc23_ac12_custom_range_includes_the_whole_end_day(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    day = date(2026, 12, 1)
    asyncio.run(ordering_service.list_staff_orders(db, preset="custom", date_from=day, date_to=day))
    params = _list_params(db)
    start, end = params["created_from"], params["created_to"]
    assert start == datetime(2026, 12, 1, 0, 0, tzinfo=_HCM)
    assert end == datetime(2026, 12, 2, 0, 0, tzinfo=_HCM)
    inside = datetime(2026, 12, 1, 16, 30, tzinfo=UTC)
    opening = datetime(2026, 11, 30, 17, 0, tzinfo=UTC)
    next_day = datetime(2026, 12, 1, 17, 0, tzinfo=UTC)
    assert start <= opening < end
    assert start <= inside < end
    assert not (start <= next_day < end)
    sql = db.statements[-1][0]
    assert "o.order_created_date >= :created_from" in sql
    assert "o.order_created_date < :created_to" in sql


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
        response = client.get("/api/v1/ordering/staff/orders?page=2")
    assert response.status_code == 200
    assert seen == [2]
    form = response.text.split("</form>", 1)[0]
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
            "amount_presets": ordering_service.STAFF_INVOICE_AMOUNT_PRESETS,
            "payment_combos": ordering_service.STAFF_PAYMENT_COMBOS,
            "prev_query": None,
            "next_query": None,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        response = client.get("/api/v1/ordering/staff/orders")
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
            "amount_presets": ordering_service.STAFF_INVOICE_AMOUNT_PRESETS,
            "payment_combos": ordering_service.STAFF_PAYMENT_COMBOS,
            "prev_query": None,
            "next_query": None,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        full = client.get("/api/v1/ordering/staff/orders")
        partial = client.get(
            "/api/v1/ordering/staff/orders?q=7k",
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
        asyncio.run(ordering_service.list_staff_orders(db, q=q))
    patterns = [
        params["q"]
        for _sql, params in db.statements
        if "limit" in params
    ][-4:]
    assert patterns == [
        "%nguyen thai thuy%",
        "%nguyen thai thuy%",
        "%thuy%",
        "%duong%",
    ]
    sql = db.statements[-1][0]
    assert "translate(lower(o.order_customer_name)" in sql
    assert ordering_repository._fold_vi("Nguyễn Thái Thuỳ Dương") == "nguyen thai thuy duong"
    assert ordering_repository._fold_vi("Nguyễn Thái Thùy") == "nguyen thai thuy"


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
    page = asyncio.run(ordering_service.list_staff_orders(db))
    assert [order["order_code"] for order in page["orders"]] == ["NEWEST01", "OLDEST01"]
    assert "ORDER BY o.order_created_date DESC" in db.statements[-1][0]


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
    page = asyncio.run(ordering_service.list_staff_orders(db, amount_preset="from_1m"))
    params = _list_params(db)
    assert params["amount_min"] == 1_000_000
    assert params["amount_max"] == 2_000_000
    sql = db.statements[-1][0]
    assert "o.order_total_price >= :amount_min" in sql
    assert "o.order_total_price < :amount_max" in sql
    assert [order["order_code"] for order in page["orders"]] == ["A1200000"]
    assert page["filters"]["amount_preset"] == "from_1m"

    where, where_params = ordering_repository._staff_where(
        status=None, created_from=None, created_to=None, q=None,
        amount_min=1_000_000, amount_max=2_000_000, amount_max_exclusive=True,
    )
    assert "o.order_total_price" in where
    assert where_params["amount_min"] == 1_000_000
    assert where_params["amount_max"] == 2_000_000

    empty = {
        "orders": [], "total": 0, "page": 1, "page_size": 20, "page_count": 1,
        "filters": {
            "status": "", "preset": "all", "date_from": "", "date_to": "", "q": "",
            "amount_preset": "all", "amount_from": "", "amount_to": "",
            "payment_method": "", "payment_status": "", "payment_combo": "all",
        },
        "statuses": tuple(ordering_service.STAFF_ORDER_STATUS_LABELS.items()),
        "presets": ordering_service.STAFF_TIME_PRESETS,
        "amount_presets": ordering_service.STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": ordering_service.STAFF_PAYMENT_COMBOS,
        "prev_query": None, "next_query": None,
    }
    calls = []

    async def tracking(_db, **kwargs):
        calls.append(kwargs)
        return empty

    with _client(monkeypatch, list_staff_orders=tracking) as client:
        bad = client.get(
            "/api/v1/ordering/staff/orders"
            "?amount_preset=custom&amount_from=200000&amount_to=100000"
        )
        page_html = client.get("/api/v1/ordering/staff/orders")
        combined = client.get(
            "/api/v1/ordering/staff/orders"
            "?status=PENDING&amount_preset=from_1m&q=7K3"
        )
    assert bad.status_code == 200
    assert "Giá trị từ không được lớn hơn giá trị đến" in bad.text
    assert calls[0] == {"preset": "all", "page": 1}
    assert page_html.status_code == 200
    assert 'name="amount_preset"' in page_html.text
    assert "Giá trị đơn hàng" in page_html.text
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
    page = asyncio.run(ordering_service.list_staff_orders(
        db,
        preset="all",
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
        amount_preset="all",
        amount_from=1,
        amount_to=2,
    ))
    params = _list_params(db)
    assert "amount_min" not in params
    assert "created_from" not in params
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
    asyncio.run(ordering_service.list_staff_orders(
        db, payment_method="QR", payment_status="PAID",
    ))
    params = _list_params(db)
    assert params["payment_method"] == "QR"
    assert params["payment_status"] == "PAID"
    sql = db.statements[-1][0]
    assert "payment.payment_name = :payment_method" in sql
    assert "o.order_payment_status = :payment_status" in sql

    page = asyncio.run(ordering_service.list_staff_orders(db, payment_method="COD"))
    assert page["filters"]["payment_method"] == "COD"
    assert "payment_status" not in page["filters"]
    list_params = [p for _sql, p in db.statements if "limit" in p][-1]
    assert list_params["payment_method"] == "COD"
    assert "payment_status" not in list_params


# UC-23 AC-23: Phương thức TT AND với lọc khác; URL sót payment_status bị bỏ qua.
def test_uc23_ac23_payment_and_with_other_filters_and_ui(monkeypatch):
    _patch_tx(monkeypatch)
    fixed = datetime(2026, 12, 1, 15, 0, tzinfo=_HCM)
    monkeypatch.setattr(ordering_service, "_staff_now", lambda: fixed)
    db = FakeDb()
    asyncio.run(ordering_service.list_staff_orders(
        db, status="PENDING", preset="last_7",
        payment_method="QR", payment_status="PAID", q="7K3",
    ))
    params = _list_params(db)
    assert params["status"] == "PENDING"
    assert params["payment_method"] == "QR"
    assert params["payment_status"] == "PAID"
    assert params["q"] == "%7k3%"
    assert "created_from" in params

    empty = {
        "orders": [], "total": 0, "page": 1, "page_size": 20, "page_count": 1,
        "filters": {
            "status": "", "preset": "all", "date_from": "", "date_to": "", "q": "",
            "amount_preset": "all", "amount_from": "", "amount_to": "",
            "payment_method": "",
        },
        "statuses": tuple(ordering_service.STAFF_ORDER_STATUS_LABELS.items()),
        "presets": ordering_service.STAFF_TIME_PRESETS,
        "amount_presets": ordering_service.STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": ordering_service.STAFF_PAYMENT_COMBOS,
        "prev_query": None, "next_query": None,
    }
    calls = []

    async def tracking(_db, **kwargs):
        calls.append(kwargs)
        return empty

    with _client(monkeypatch, list_staff_orders=tracking) as client:
        page = client.get("/api/v1/ordering/staff/orders")
        filtered = client.get(
            "/api/v1/ordering/staff/orders"
            "?status=PENDING&payment_method=QR&payment_status=PAID&preset=last_7"
        )
        cod_only = client.get("/api/v1/ordering/staff/orders?payment_method=COD")
    assert page.status_code == 200
    assert "Phương thức thanh toán" in page.text
    assert "Phương thức TT" in page.text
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


# UC-23 AC-24 (điều chỉnh UI staff): 7 cột + thao tác Xác nhận/Hủy trên list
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
    page = asyncio.run(ordering_service.list_staff_orders(db))
    order = page["orders"][0]
    assert order["created_date_label"] == "01/12/2026"
    assert order["created_time_label"] == "10:00"
    assert order["created_label"] == "01/12/2026 10:00"
    assert order["can_confirm"] is True
    assert order["can_cancel"] is True
    assert order["payment_label"] == "COD"

    async def listing(_db, **_kwargs):
        return {
            **page,
            "payment_combos": ordering_service.STAFF_PAYMENT_COMBOS,
        }

    with _client(monkeypatch, list_staff_orders=listing) as client:
        html = client.get("/api/v1/ordering/staff/orders")
    assert html.status_code == 200
    assert "orders-table" in html.text
    assert "col-customer" in html.text
    assert "orders-card" in html.text
    assert "<th>Trạng thái thanh toán</th>" not in html.text
    assert "<th>Phương thức TT</th>" in html.text
    assert "01/12/2026 10:00" in html.text
    assert "customer-name" in html.text
    assert "btn-confirm" in html.text
    assert "btn-cancel" in html.text
    assert "pager-numbered" in html.text
    assert "Danh sách hóa đơn" not in html.text
