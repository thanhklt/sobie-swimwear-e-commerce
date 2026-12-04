"""Kiểm tra xem hóa đơn của Nhân viên (UC-27)."""

import asyncio
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace

from app.modules.ordering import service as ordering_service


def _patch_tx(monkeypatch):
    @asynccontextmanager
    async def passthrough(_db):
        yield _db

    monkeypatch.setattr(ordering_service, "transaction", passthrough)


class FakeDb:
    def __init__(self):
        self.statements = []

    async def exec(self, statement, params=None):
        self.statements.append((str(statement), dict(params or {})))

        class Result:
            def mappings(_self):
                return _self

            def one_or_none(_self):
                return None

            def first(_self):
                return None

        return Result()


def _invoice(code, email):
    return {
        "invoice_id": f"HD-{code}",
        "invoice_created_date": datetime(2026, 12, 1, 8, 30, tzinfo=UTC),
        "invoice_snapshot_json": {
            "items": [{
                "product_name": "Bikini",
                "size": "M",
                "color": "",
                "image_url": "https://cdn.example/bikini.jpg",
                "quantity": 1,
                "unit_price": 500_000,
                "discounted_unit_price": 450_000,
                "discount_amount": 50_000,
            }],
            "subtotal": 500_000,
            "product_discount": 50_000,
            "order_discount": 0,
            "shipping_fee": 30_000,
            "total_payment": 480_000,
            "customer": {
                "name": "Khách",
                "phone": "0901234567",
                "email": email,
                "address": "1 Đường A, Phường B, TP.HCM",
            },
            "payment_method": "COD",
            "payment_status": "PAID",
        },
        "order_code": code,
    }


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


def _detail(**overrides):
    detail = {
        "order_code": "B6TQ2R5D", "order_status": "SHIPPING", "status_label": "Đang giao hàng",
        "payment_label": "COD", "payment_status_label": "Chưa thanh toán",
        "customer_name": "A", "phone": "090", "email": "a@example.test", "address": "HCM",
        "created_label": "01/12/2026 10:00", "lines": [], "line_count": 0, "history": [],
        "subtotal": 1, "discount_amount": 0, "shipping_fee": 0, "total": 1,
        "has_invoice": False, "invoice_id": None,
        "paid_qr": False, "can_confirm": False, "can_cancel": False,
        "can_handoff": False, "can_view_invoice": False,
    }
    detail.update(overrides)
    return detail


# Snapshot seed cũ (phẳng) vẫn map đủ khách / tổng tiền
def test_uc27_legacy_seed_snapshot_maps_customer_and_totals(monkeypatch):
    _patch_tx(monkeypatch)

    async def load(_db, code):
        return {
            "invoice_id": f"HD-{code}",
            "invoice_created_date": datetime(2026, 12, 1, 8, 30, tzinfo=UTC),
            "order_code": code,
            "invoice_snapshot_json": {
                "items": [{
                    "product_name": "Wetsuit",
                    "size": "M",
                    "quantity": 3,
                    "unit_price": 990_000,
                    "discounted_unit_price": 990_000,
                }],
                "order_code": code,
                "total_price": 2_982_000,
                "shipping_fee": 12_000,
                "customer_name": "Khách Hàng Demo",
                "customer_email": "customer@gmail.com",
                "payment_method": "COD",
                "discount_amount": 0,
                "shipping_address": {
                    "city": "TP. Hồ Chí Minh",
                    "ward": "Phường Chợ Quán",
                    "house_number": "273 An Dương Vương",
                },
                "customer_phone_number": "0900000003",
            },
        }

    async def no_order(*_args, **_kwargs):
        return None

    monkeypatch.setattr(ordering_service.repository, "get_invoice_by_order_code", load)
    monkeypatch.setattr(ordering_service.repository, "get_order_by_code", no_order)
    invoice = asyncio.run(ordering_service.get_staff_invoice(object(), "D3M00003"))
    assert invoice["customer_name"] == "Khách Hàng Demo"
    assert invoice["phone"] == "0900000003"
    assert invoice["email"] == "customer@gmail.com"
    assert invoice["address"] == "273 An Dương Vương, Phường Chợ Quán, TP. Hồ Chí Minh"
    assert invoice["subtotal"] == 2_970_000
    assert invoice["product_discount"] == 0
    assert invoice["order_discount"] == 0
    assert invoice["shipping_fee"] == 12_000
    assert invoice["total"] == 2_982_000
    assert invoice["lines"][0]["name"] == "Wetsuit"
    assert invoice["lines"][0]["quantity"] == 3
    assert invoice["lines"][0]["line_total"] == 2_970_000
    assert invoice["lines"][0]["image_url"] == ""
    assert invoice["payment_label"] == "COD"
    assert invoice["payment_status"] == ""
    assert invoice["payment_status_label"] == "—"


# UC-27 AC-3: Nhân viên xem mọi hóa đơn
def test_uc27_ac3_staff_invoice_is_not_limited_to_one_customer(monkeypatch):
    _patch_tx(monkeypatch)
    db = FakeDb()
    asyncio.run(ordering_repository_invoice(db))
    sql = db.statements[0][0]
    assert "WHERE o.order_code = :order_code" in sql
    assert "order_account_key" not in sql

    stored = {
        "7K3M9Q2X": _invoice("7K3M9Q2X", "a@example.test"),
        "4HZP8W1N": _invoice("4HZP8W1N", "b@example.test"),
    }

    async def load(_db, code):
        return stored.get(code)

    async def status(*_args, **_kwargs):
        return "DELIVERED"

    async def count_invoices(_db, **_kwargs):
        return 2

    async def list_invoices(_db, *, limit=20, offset=0, **_kwargs):
        return [
            {
                "invoice_id": "HD-7K3M9Q2X",
                "invoice_created_date": datetime(2026, 12, 1, 8, 30, tzinfo=UTC),
                "order_code": "7K3M9Q2X",
                "order_customer_name": "Khách A",
                "order_customer_phone_number": "0901111111",
                "invoice_total": 480_000,
                "payment_name": "COD",
            },
            {
                "invoice_id": "HD-4HZP8W1N",
                "invoice_created_date": datetime(2026, 11, 30, 10, 0, tzinfo=UTC),
                "order_code": "4HZP8W1N",
                "order_customer_name": "Khách B",
                "order_customer_phone_number": "0902222222",
                "invoice_total": 300_000,
                "payment_name": "QR",
            },
        ][offset:offset + limit]

    monkeypatch.setattr(ordering_service.repository, "get_invoice_by_order_code", load)
    monkeypatch.setattr(ordering_service.repository, "order_status_by_code", status)
    monkeypatch.setattr(ordering_service.repository, "count_staff_invoices", count_invoices)
    monkeypatch.setattr(ordering_service.repository, "list_staff_invoices", list_invoices)

    listing = asyncio.run(ordering_service.list_staff_invoices(object()))
    assert listing["total"] == 2
    assert {row["invoice_id"] for row in listing["invoices"]} == {"HD-7K3M9Q2X", "HD-4HZP8W1N"}
    assert {row["customer_name"] for row in listing["invoices"]} == {"Khách A", "Khách B"}

    first = asyncio.run(ordering_service.get_staff_invoice(object(), "7K3M9Q2X"))
    second = asyncio.run(ordering_service.get_staff_invoice(object(), "4HZP8W1N"))
    assert first["invoice_id"] == "HD-7K3M9Q2X"
    assert second["invoice_id"] == "HD-4HZP8W1N"
    assert first["email"] == "a@example.test"
    assert second["email"] == "b@example.test"
    assert first["issued_label"] == "01/12/2026 15:30"
    assert first["subtotal"] == 500_000
    assert first["total"] == 480_000
    assert first["shipping_fee"] == 30_000
    assert first["payment_label"] == "COD"
    assert first["payment_status"] == "PAID"
    assert first["payment_status_label"] == "Đã thanh toán"
    assert first["lines"][0]["name"] == "Bikini"
    assert first["lines"][0]["line_total"] == 450_000
    assert first["lines"][0]["image_url"] == "https://cdn.example/bikini.jpg"

    async def fake_list(_db, **_kwargs):
        return listing

    with _client(monkeypatch, list_staff_invoices=fake_list) as client:
        page = client.get("/api/v1/ordering/staff/orders?view=invoices")
    assert page.status_code == 200
    assert "HD-7K3M9Q2X" in page.text
    assert "HD-4HZP8W1N" in page.text
    assert "Khách A" in page.text
    assert "Khách B" in page.text
    assert "Quản lý hóa đơn" in page.text
    assert "Danh sách hóa đơn" in page.text
    assert "Chi tiết hóa đơn" in page.text
    assert listing["invoices"][0]["payment_label"] == "COD"
    assert listing["invoices"][1]["payment_label"] == "QR CODE"
    assert "Trạng thái thanh toán" not in page.text
    assert "Đặt lại" in page.text
    assert "filters-primary" in page.text
    assert 'placeholder="VD: 500.000"' in page.text
    assert "ordering-staff-filters.js" in page.text
    assert "ordering-staff-invoices.js" in page.text
    assert page.headers.get("cache-control") == "no-store"


# UC-27 AC-6: Tìm kiếm danh sách hóa đơn theo nhiều trường
def test_uc27_ac6_invoice_list_search_or_fields(monkeypatch):
    _patch_tx(monkeypatch)
    captured = {}

    async def count_invoices(_db, **kwargs):
        captured.update(kwargs)
        return 1

    async def list_invoices(_db, **kwargs):
        return [{
            "invoice_id": "HD-7K3M9Q2X",
            "invoice_created_date": datetime(2026, 12, 1, 8, 30, tzinfo=UTC),
            "order_code": "7K3M9Q2X",
            "order_customer_name": "Nguyễn Văn A",
            "order_customer_phone_number": "0901234567",
            "invoice_total": 480_000,
            "payment_name": "COD",
        }]

    monkeypatch.setattr(ordering_service.repository, "count_staff_invoices", count_invoices)
    monkeypatch.setattr(ordering_service.repository, "list_staff_invoices", list_invoices)
    result = asyncio.run(ordering_service.list_staff_invoices(object(), q="0901234567"))
    assert result["total"] == 1
    assert captured["q"] == "0901234567"
    assert result["invoices"][0]["phone"] == "0901234567"

    where, params = ordering_service.repository._staff_invoice_where(q="Nguyen")
    assert "invoice.invoice_id" in where
    assert "order_customer_name" in where
    assert "order_customer_phone_number" in where
    assert "q" in params


# UC-27 AC-7: Lọc PTTT, thời gian và tổng snapshot
def test_uc27_ac7_invoice_list_filters_and_snapshot_total(monkeypatch):
    _patch_tx(monkeypatch)
    captured = {}

    async def count_invoices(_db, **kwargs):
        captured.update(kwargs)
        return 0

    async def list_invoices(_db, **kwargs):
        return []

    monkeypatch.setattr(ordering_service.repository, "count_staff_invoices", count_invoices)
    monkeypatch.setattr(ordering_service.repository, "list_staff_invoices", list_invoices)
    result = asyncio.run(ordering_service.list_staff_invoices(
        object(), payment="COD", amount_preset="from_1m",
    ))
    assert result["total"] == 0
    assert captured["payment"] == "COD"
    assert captured["amount_min"] == 1_000_000
    assert captured["amount_max"] == 2_000_000
    assert captured["amount_max_exclusive"] is True

    where, params = ordering_service.repository._staff_invoice_where(
        amount_min=1_000_000, amount_max=2_000_000, amount_max_exclusive=True,
    )
    assert "total_payment" in where
    assert "total_price" in where
    assert params["amount_min"] == 1_000_000
    assert params["amount_max"] == 2_000_000

    empty = {
        "invoices": [], "total": 0, "page": 1, "page_size": 5, "page_count": 1,
        "filters": {
            "q": "", "payment": "", "preset": "all", "date_from": "", "date_to": "",
            "amount_preset": "all", "amount_from": "", "amount_to": "", "sort": "issued_desc",
        },
        "presets": ordering_service.STAFF_INVOICE_TIME_PRESETS,
        "payments": ordering_service.STAFF_INVOICE_PAYMENT_FILTERS,
        "amount_presets": ordering_service.STAFF_INVOICE_UI_AMOUNT_PRESETS,
        "sort_options": ordering_service.STAFF_INVOICE_SORT_OPTIONS,
        "selected": "", "selected_invoice": None, "pager_items": [], "base_query": "view=invoices",
        "today_hcm": "2026-12-01",
        "prev_query": None, "next_query": None,
    }
    calls = []

    async def tracking(_db, **kwargs):
        calls.append(kwargs)
        return empty

    with _client(monkeypatch, list_staff_invoices=tracking) as client:
        bad = client.get(
            "/api/v1/ordering/staff/orders?view=invoices"
            "&amount_preset=custom&amount_from=200000&amount_to=100000"
        )
        empty_page = client.get("/api/v1/ordering/staff/orders?view=invoices&q=ZZZZZZZZ")
    assert bad.status_code == 200
    assert "Giá trị từ không được lớn hơn giá trị đến" in bad.text
    assert calls[0] == {"preset": "all", "page": 1}
    assert empty_page.status_code == 200
    assert "Không tìm thấy hóa đơn phù hợp" in empty_page.text


def ordering_repository_invoice(db):
    from app.modules.ordering import repository
    return repository.get_invoice_by_order_code(db, "7K3M9Q2X")


# UC-27 AC-4: Không có thao tác sửa
def test_uc27_ac4_invoice_page_is_read_only(monkeypatch):
    writes = []

    async def invoice(_db, _code):
        return {
            "invoice_id": "HD-7K3M9Q2X", "order_code": "7K3M9Q2X", "issued_label": "01/12/2026 15:30",
            "issued_display": "01/12/2026 · 15:30",
            "customer_name": "Khách A", "recipient_name": "Khách A", "phone": "090", "email": "a@example.test",
            "address": "HCM", "lines": [], "subtotal": 1, "product_discount": 0,
            "order_discount": 0, "discount_total": 0, "shipping_fee": 0, "total": 1,
            "payment_name": "COD", "payment_label": "COD",
            "payment_status": "PAID", "payment_status_label": "Đã thanh toán",
        }

    async def write(*_args, **_kwargs):
        writes.append(True)

    monkeypatch.setattr(ordering_service.repository, "confirm_order", write)
    monkeypatch.setattr(ordering_service.repository, "cancel_order", write)
    with _client(monkeypatch, get_staff_invoice=invoice) as client:
        page = client.get("/api/v1/ordering/staff/orders/7K3M9Q2X/invoice?from=invoices")
        rejected = client.post(
            "/api/v1/ordering/staff/orders/7K3M9Q2X/invoice",
            headers={"Origin": "http://testserver"},
        )
    assert page.status_code == 200
    assert "<form" not in page.text
    assert "Sửa" not in page.text
    assert "Xóa" not in page.text
    assert "Quay lại đơn hàng" not in page.text
    assert 'href="/api/v1/ordering/staff/orders?view=invoices"' in page.text
    assert "Trạng thái thanh toán" not in page.text
    assert rejected.status_code == 405
    assert writes == []


# UC-27 AC-5: Đơn chưa giao thành công
def test_uc27_ac5_invoice_link_only_when_delivered(monkeypatch):
    async def detail(_db, code):
        if code == "B6TQ2R5D":
            return _detail()
        return _detail(
            order_code="7K3M9Q2X", order_status="DELIVERED", status_label="Đã giao hàng",
            can_view_invoice=True,
        )

    with _client(monkeypatch, get_staff_order=detail) as client:
        shipping = client.get("/api/v1/ordering/staff/orders/B6TQ2R5D")
        delivered = client.get("/api/v1/ordering/staff/orders/7K3M9Q2X")
    assert shipping.status_code == 200
    assert "Xem hóa đơn" not in shipping.text
    assert delivered.status_code == 200
    assert '<a class="button-ghost" href="/api/v1/ordering/staff/orders/7K3M9Q2X/invoice?from=order">Xem hóa đơn</a>' in delivered.text
    assert 'class="invoice-back"' in delivered.text
