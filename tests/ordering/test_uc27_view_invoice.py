"""Nghiệm thu UC-27 qua endpoint thật và PostgreSQL dành riêng cho test."""

import json
from contextlib import ExitStack
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

STAFF_LIST = "/portal/ordering/invoices"
STOREFRONT_ORDERS = "/account/orders"
SNAPSHOT = {
    "items": [{
        "product_name": "Áo bơi lưu trên hóa đơn",
        "quantity": 2,
        "unit_price": 200000,
        "discounted_unit_price": 180000,
        "discount_amount": 40000,
    }],
    "subtotal": 400000,
    "product_discount": 40000,
    "order_discount": 10000,
    "shipping_fee": 12000,
    "total_payment": 362000,
    "customer": {
        "name": "Người nhận của đơn",
        "phone": "0901234567",
        "address": "11 Đường Hồ Chí Minh, Phường Sài Gòn",
        "email": "saved@example.com",
    },
    "payment_method": "COD",
    "payment_status": "PAID",
}


@pytest.fixture
def invoices(pr25):
    with ExitStack() as cleanup:
        def order(account, *, status="DELIVERED", snapshot=SNAPSHOT, issued_at=None, code=None, payment="COD"):
            code = code or uuid4().hex[:8].upper()
            key = pr25.sql("""
                INSERT INTO ordering."order" (
                    order_code, order_account_key, order_payment_key, order_customer_name,
                    order_customer_phone_number, order_customer_house_number, order_customer_ward,
                    order_customer_city, order_shipping_fee, order_total_price, order_status
                )
                SELECT $1, $2, payment_key, 'Tên hiện hành', '0919999999', 'Địa chỉ hiện hành',
                       'Sài Gòn', 'Hồ Chí Minh', 12000, 362000, $3
                FROM ordering.payment WHERE payment_name = $4
                RETURNING order_key
            """, code, account.key, status, payment)[0][0]
            cleanup.callback(pr25.sql, 'DELETE FROM ordering."order" WHERE order_key = $1', key)
            invoice_id = f"HD-{code}"
            if snapshot is not None:
                pr25.sql("""
                    INSERT INTO ordering.invoice (
                        invoice_id, invoice_order_key, invoice_created_date, invoice_snapshot_json
                    ) VALUES ($1, $2, $3, $4::jsonb)
                """, invoice_id, key, issued_at or datetime(2026, 12, 1, 18, 15, tzinfo=UTC),
                    json.dumps(snapshot, ensure_ascii=False))
                cleanup.callback(pr25.sql, "DELETE FROM ordering.invoice WHERE invoice_order_key = $1", key)
            return SimpleNamespace(
                id=invoice_id, detail=f"{STOREFRONT_ORDERS}/{code}",
                storefront=f"{STOREFRONT_ORDERS}/{code}/invoice", portal=f"{STAFF_LIST}/{invoice_id}",
            )

        def portal(role):
            tag = uuid4().hex[:10].upper()
            prefix = "NV" if role == "employee" else "AD"
            key = pr25.sql("""
                INSERT INTO identity.account (
                    account_id, account_role_key, account_email, account_hash_password,
                    account_name, account_phone_number, account_date_of_birth
                )
                SELECT $1, role_key, $2, crypt('test-uc27', gen_salt('bf', 4)),
                       'Test UC-27', $3, DATE '1990-01-01'
                FROM identity.role WHERE role_code = $4
                RETURNING account_key
            """, f"{prefix}-{tag}-20261201-0001", f"{tag.lower()}@example.com",
                "0" + str(int(tag, 16)).zfill(13), role)[0][0]
            cleanup.callback(pr25.sql, "DELETE FROM identity.account WHERE account_key = $1", key)
            browser = pr25.client(SimpleNamespace(key=key))
            browser.cookies.set("portal_session", browser.cookies.get("storefront_session"))
            browser.cookies.delete("storefront_session")
            return browser

        yield SimpleNamespace(order=order, portal=portal)


# UC-27 AC-1: Khách xem hóa đơn của mình.
def test_uc27_ac1_customer_sees_saved_invoice(pr25, invoices):
    owner = pr25.customer()
    invoice = invoices.order(owner)
    browser = pr25.client(owner)
    order_page = browser.get(invoice.detail)
    assert order_page.status_code == 200
    assert f'href="{invoice.storefront}"' in order_page.text

    response = browser.get(invoice.storefront)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    for text in (
        invoice.id, "02/12/2026 01:15", "Áo bơi lưu trên hóa đơn", "200.000₫", "180.000₫",
        "40.000₫", "400.000₫", "10.000₫", "12.000₫", "362.000₫", "Người nhận của đơn",
        "0901234567", "saved@example.com", "11 Đường Hồ Chí Minh", "COD",
    ):
        assert text in response.text
    assert "Địa chỉ hiện hành" not in response.text


# UC-27 AC-1 và AC-3: Đơn giá theo nhóm và thành tiền đã lưu hiển thị đúng cho cả hai vai trò.
def test_uc27_saved_price_groups_are_displayed(pr25, invoices):
    owner = pr25.customer()
    snapshot = {
        **SNAPSHOT,
        "items": [{
            "product_name": "Áo bơi theo nhóm đơn giá", "quantity": 3,
            "unit_price": 100_000, "discounted_unit_price": None, "discount_amount": 2,
            "line_total": 299_998,
            "unit_price_groups": [
                {"quantity": 2, "unit_price": 99_999}, {"quantity": 1, "unit_price": 100_000},
            ],
        }],
        "subtotal": 300_000, "product_discount": 2, "order_discount": 0,
        "total_payment": 311_998,
    }
    invoice = invoices.order(owner, snapshot=snapshot)

    customer = pr25.client(owner).get(invoice.storefront)
    assert customer.status_code == 200
    assert "2 × 99.999₫ + 1 × 100.000₫" in customer.text
    assert "299.998₫" in customer.text
    employee = invoices.portal("employee").get(STAFF_LIST, params={"selected": invoice.id})
    assert employee.status_code == 200
    assert "2 × 99.999 đ + 1 × 100.000 đ" in employee.text
    assert "299.998 đ" in employee.text


# UC-27 AC-2: Khách không xem được hóa đơn của người khác.
def test_uc27_ac2_customer_cannot_open_another_invoice(pr25, invoices):
    invoice = invoices.order(pr25.customer())
    response = pr25.client(pr25.customer()).get(invoice.storefront)
    assert response.status_code == 404
    assert "Không tìm thấy hóa đơn." in response.text
    assert "Người nhận của đơn" not in response.text
    assert response.headers["cache-control"] == "no-store"


# UC-27 AC-3 và 1a: Nhân viên xem mọi hóa đơn, mới nhất trước, tìm theo mã.
def test_uc27_ac3_employee_sees_invoices_across_accounts(pr25, invoices):
    search_prefix = uuid4().hex[:5].upper()
    first = invoices.order(
        pr25.customer(), code=f"{search_prefix}001", issued_at=datetime(2026, 12, 1, 18, tzinfo=UTC),
    )
    second = invoices.order(
        pr25.customer(), code=f"{search_prefix}002", issued_at=datetime(2026, 12, 1, 19, tzinfo=UTC),
    )

    employee = invoices.portal("employee")
    response = employee.get(STAFF_LIST, params={"q": search_prefix.lower()})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.text.index(second.id) < response.text.index(first.id)
    filtered = employee.get(STAFF_LIST, params={"q": first.id.lower()})
    assert first.id in filtered.text and second.id not in filtered.text
    deep_link = employee.get(second.portal)
    assert deep_link.status_code == 303
    assert deep_link.headers["location"] == f"{STAFF_LIST}?selected={second.id}"
    detail = employee.get(deep_link.headers["location"])
    assert detail.status_code == 200
    assert f'<p class="invoice-detail-id">{second.id}</p>' in detail.text
    for text in ("0901234567", "11 Đường Hồ Chí Minh", "Đã thanh toán"):
        assert text in detail.text
    assert "Địa chỉ hiện hành" not in detail.text
    assert "0919999999" not in detail.text
    assert employee.get(f"{STAFF_LIST}/HD-{uuid4().hex[:8]}").status_code == 404
    admin = invoices.portal("admin")
    assert admin.get(STAFF_LIST).status_code == 403
    assert admin.get(second.portal).status_code == 403


# UC-27 AC-7: Khung chi tiết theo trang đã lọc, liên kết trực tiếp vẫn mở đúng hóa đơn.
def test_uc27_ac7_selected_invoice_follows_filtered_page(pr25, invoices, monkeypatch):
    from app.modules.ordering.services import invoices as invoice_service

    monkeypatch.setattr(invoice_service, "STAFF_INVOICE_PAGE_SIZE", 1)
    prefix = uuid4().hex[:5].upper()
    owner = pr25.customer()
    qr = invoices.order(
        owner, code=f"{prefix}001", payment="QR", snapshot={**SNAPSHOT, "payment_method": "QR"},
        issued_at=datetime(2026, 12, 1, 18, tzinfo=UTC),
    )
    cod = invoices.order(
        owner, code=f"{prefix}002", issued_at=datetime(2026, 12, 1, 19, tzinfo=UTC),
    )
    employee = invoices.portal("employee")

    for params in (
        {"page": 1, "payment": "QR", "selected": cod.id},
        {"page": 1, "sort": "issued_asc", "selected": cod.id},
        {"page": 2, "selected": cod.id},
    ):
        result = employee.get(STAFF_LIST, params={"q": prefix, **params}, headers={"HX-Request": "true"})
        assert result.status_code == 200
        assert f'<p class="invoice-detail-id">{qr.id}</p>' in result.text
        assert cod.id not in result.text
        assert f'/portal/ordering/orders/{qr.id[3:]}/invoice.pdf' in result.text

    direct = employee.get(STAFF_LIST, params={"q": cod.id, "selected": qr.id})
    assert f'<p class="invoice-detail-id">{qr.id}</p>' in direct.text
    assert "Đã bỏ bộ lọc" in direct.text

    empty = employee.get(STAFF_LIST, params={"q": f"missing-{prefix}", "page": 1, "selected": cod.id})
    assert "Không tìm thấy hóa đơn phù hợp" in empty.text
    assert "Chưa có hóa đơn được chọn" in empty.text
    assert "data-pdf-download" not in empty.text


# UC-27 AC-4: Hóa đơn chỉ đọc.
def test_uc27_ac4_invoice_cannot_be_modified(pr25, invoices):
    owner = pr25.customer()
    invoice = invoices.order(owner)
    employee = invoices.portal("employee")
    customer = pr25.client(owner)
    for browser, url in ((employee, invoice.portal), (customer, invoice.storefront)):
        assert browser.put(url, headers=pr25.origin, json={"total_payment": 1}).status_code == 405
        assert browser.delete(url, headers=pr25.origin).status_code == 405
    assert pr25.sql(
        "SELECT invoice_snapshot_json->>'total_payment' FROM ordering.invoice WHERE invoice_id = $1",
        invoice.id,
    )[0][0] == "362000"


# UC-27 AC-5 và E2: Đơn chưa giao thành công không có liên kết xem hóa đơn.
@pytest.mark.parametrize("status", ["SHIPPING", "DELIVERED"])
def test_uc27_ac5_no_link_when_invoice_is_unavailable(pr25, invoices, status):
    owner = pr25.customer()
    order = invoices.order(owner, status=status, snapshot=None)
    browser = pr25.client(owner)
    detail = browser.get(order.detail)
    assert detail.status_code == 200
    assert "Xem hóa đơn" not in detail.text
    response = browser.get(order.storefront)
    assert response.status_code == 404
    assert "Đơn chưa có hóa đơn." in response.text
