"""UC-41 – kiểm tra kết quả HTML trên PostgreSQL uc01test."""

from uuid import uuid4
from urllib.parse import urlencode

import pytest

from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.search.routers import portal_search as router

PAGE = "/portal/search"
SUGGEST = PAGE + "/suggestions"


@pytest.fixture
def staff(pr25, monkeypatch):
    monkeypatch.setattr(router, "session_factory", pr25.sessions)
    return pr25.staff_client()


@pytest.fixture
def order(pr25):
    customer = pr25.customer()
    code = uuid4().hex[:8].upper()
    name = "Hải " + code
    phone = "09" + str(uuid4().int)[-8:]
    pr25.sql("""
        UPDATE identity.account SET account_name=$1, account_phone_number=$2,
        account_status='LOCKED' WHERE account_key=$3
    """, name, phone, customer.key)
    pr25.sql("""
        INSERT INTO ordering."order" (
            order_code, order_account_key, order_payment_key, order_customer_name,
            order_customer_phone_number, order_customer_house_number, order_customer_ward,
            order_customer_city, order_shipping_fee, order_total_price
        ) SELECT $1, $2, payment_key, $3, $4, '1', 'Phường 1', 'Huế', 0, 250000
          FROM ordering.payment WHERE payment_name='COD'
    """, code, customer.key, name, phone)
    try:
        yield code, customer, phone
    finally:
        pr25.sql('DELETE FROM ordering."order" WHERE order_code=$1 AND order_account_key=$2', code, customer.key)


def test_uc41_ac1_employee_finds_order_by_code(staff, order):
    code, _, _ = order
    result = staff.get(SUGGEST, params={"q": "#" + code})
    assert result.status_code == 200
    assert f'href="/portal/ordering/orders/{code}"' in result.text
    assert "Chưa xử lý" in result.text and "250.000 đ" in result.text
    assert f"/portal/ordering/orders/{code}" not in staff.get(SUGGEST, params={"q": "##"}).text


def test_uc41_ac2_employee_finds_customer_in_orders_and_customers(staff, order):
    code, customer, phone = order
    result = staff.get(SUGGEST, params={"q": phone, "role": "admin"}).text
    assert f"/customers/{customer.key}" in result and "Bị khóa" in result
    assert f"/portal/ordering/orders/{code}" in result
    folded = staff.get(SUGGEST, params={"q": "Hai " + code}).text
    assert f"/portal/ordering/orders/{code}" in folded and str(customer.key) not in folded
    assert str(customer.key) in staff.get(SUGGEST, params={"q": customer.email}).text
    assert "/customers/" not in staff.get(SUGGEST, params={"q": "test-pr25-staff-"}).text


def test_uc41_ac3_employee_finds_product_incl_inactive(staff, pr25):
    for status, label in [("ACTIVE", "Đang bán"), ("INACTIVE", "Ngừng bán")]:
        item = pr25.product(status=status)
        for q in [item.id, item.name.lower()]:
            html = staff.get(SUGGEST, params={"q": q}).text
            assert f"/products/{item.key}/edit" in html and label in html


@pytest.fixture
def products(pr25):
    name = "Đồ & Bơi " + uuid4().hex[:8]
    for _ in range(12):
        item = pr25.product()
        pr25.sql("UPDATE catalog.product SET product_name=$1 WHERE product_key=$2",
                 name + item.id, item.key)
    return name


def test_uc41_ac4_suggest_limit_and_total(staff, products):
    html = staff.get(SUGGEST, params={"q": products.replace("Đồ & Bơi", "Do & Boi")}).text
    assert html.count('class="ps-row"') == 5
    assert "Sản phẩm <span>12</span>" in html and html.count('role="group"') == 1


@pytest.mark.parametrize("path", [SUGGEST, PAGE])
def test_uc41_ac5_admin_sees_accounts_only(staff, pr25, monkeypatch, path):
    customer = pr25.customer()
    item = pr25.product()
    pr25.sql("UPDATE catalog.product SET product_name=$1 WHERE product_key=$2", customer.email, item.key)

    async def admin_session(*args):
        return AuthenticatedSession(uuid4(), uuid4(), Role.ADMIN, "Quản trị", "admin@example.com")

    monkeypatch.setattr("app.security.session.authenticate_session", admin_session)
    result = staff.get(path, params={"q": customer.email, "role": "employee"})
    assert f"/accounts/{customer.key}/edit" in result.text and str(item.key) not in result.text
    assert "/edit" in staff.get(path, params={"q": "test-pr25-staff-"}).text


@pytest.mark.parametrize("q", ["", "   ", " a ", "ab\x00c"])
def test_uc41_ac6_short_query(staff, q):
    assert not staff.get(SUGGEST, params={"q": q}).text
    assert "Nhập ít nhất 2 ký tự" in staff.get(PAGE, params={"q": q}).text


def test_uc41_ac7_no_results(staff):
    for path in [SUGGEST, PAGE]:
        html = staff.get(path, params={"q": "<script>missing</script>"}).text
        assert "Không tìm thấy kết quả" in html and "&lt;script&gt;" in html
        assert "<script>missing" not in html


def test_uc41_ac8_results_page_limit_and_see_all_links(staff, products):
    html = staff.get(PAGE, params={"q": "  " + products.replace(" ", "   ")}).text
    assert html.count('class="ps-row"') == 10
    assert "/portal/catalog/products?" + urlencode({"q": products}) in html
    assert f'value="{products.replace("&", "&amp;")}"' in html


@pytest.mark.parametrize("path", [SUGGEST, PAGE])
def test_uc41_ac9_requires_portal_session_no_store(pr25, staff, path):
    for client in [pr25.client(), pr25.client(pr25.customer())]:
        response = client.get(path, params={"q": "SP-"})
        assert response.status_code == 303 and "login" in response.headers["location"]
        assert "no-store" in response.headers["cache-control"]
    result = staff.get(path, params={"q": "SP-"})
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
