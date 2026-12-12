import re
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import accounts as identity_accounts
from app.modules.identity.services import sessions as identity_sessions


ABOUT = "/pages/about"
POLICY = "/pages/policy"
FAQ = "/pages/faq"
SIZE_GUIDE = "/pages/size-guide"
UNKNOWN_PATH = "/api/v1/khong-ton-tai"
HTMX_HEADERS = {"HX-Request": "true"}
INFO_PAGES = (
    (ABOUT, "Giới thiệu", ("sobie", "sứ mệnh")),
    (POLICY, "Chính sách", ("mua hàng", "vận chuyển", "bảo mật")),
    (FAQ, "Câu hỏi thường gặp", ("sản phẩm", "size", "đặt hàng", "thanh toán")),
)

BUSINESS_TABLES = (
    ("catalog.category", None),
    ("catalog.collection", None),
    ("catalog.gender", None),
    ("catalog.size", None),
    ("catalog.product", "product_updated_at"),
    ("catalog.product_collection", None),
    ("catalog.variant", None),
    ("catalog.gallery", None),
    ("shopping.cart", None),
    ("shopping.cart_item", None),
    ("shopping.cart_merge", None),
    ("ordering.payment", None),
    ('ordering."order"', "order_updated_date"),
    ("ordering.order_detail", None),
    ("ordering.order_status_history", "order_status_history_changed_time"),
    ("ordering.invoice", "invoice_created_date"),
)


@pytest.fixture
def client():
    from app.main import app

    test_client = TestClient(app, follow_redirects=False)
    try:
        yield test_client
    finally:
        test_client.close()


def _assert_full_page(html):
    assert "<html" in html
    assert '<header class="store-header"' in html
    assert '<footer class="store-footer"' in html
    assert 'id="main-content"' in html


def _assert_fragment(html):
    assert "<html" not in html
    assert '<header class="store-header"' not in html
    assert '<footer class="store-footer"' not in html


def _assert_page_content(html, heading, terms):
    assert re.search(rf"<h1\b[^>]*>[^<]*{re.escape(heading)}[^<]*</h1>", html)
    for term in terms:
        assert term in html.casefold()


def _assert_htmx_page(client, page, hrefs):
    path, heading, terms = page
    fragment = client.get(path, headers=HTMX_HEADERS)
    assert fragment.status_code == 200
    _assert_fragment(fragment.text)
    _assert_page_content(fragment.text, heading, terms)

    full_page = client.get(path)
    assert full_page.status_code == 200
    footer = re.search(r'<footer class="store-footer"[^>]*>(.*?)</footer>', full_page.text, re.S)
    assert footer is not None
    links = [
        dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        for tag in re.findall(r"<a\b([^>]*)>", footer[1])
    ]
    for href in hrefs:
        assert any(
            link.get("href") == href
            and link.get("hx-get") == path
            and link.get("hx-target") == "#main-content"
            and link.get("hx-push-url") == (href if href.endswith("#doi-tra") else "true")
            for link in links
        ), f"Thiếu liên kết HTMX {href} ở footer"


def _assert_not_found_content(html):
    _assert_page_content(html, "Không tìm thấy trang", ())
    assert re.search(r'<a\b[^>]*\bhref="/"[^>]*>\s*Về trang chủ\s*</a>', html)


def _business_snapshot(db):
    snapshot = {}
    for table, timestamp in BUSINESS_TABLES:
        latest = f"max({timestamp})" if timestamp else "NULL"
        # Hash row contents as well to detect updates in tables without timestamps.
        snapshot[table] = tuple(db.sql(f"""
            SELECT count(*), {latest},
                   md5(jsonb_agg(to_jsonb(entry) ORDER BY to_jsonb(entry))::text)
            FROM {table} AS entry
        """)[0])
    return snapshot


# UC-13 AC-1: Xem trang Giới thiệu qua liên kết Footer (HTMX)
def test_uc13_ac1_about_fragment_via_htmx(client):
    _assert_htmx_page(client, INFO_PAGES[0], (ABOUT,))


# UC-13 AC-2: Xem trang Chính sách qua liên kết Footer (HTMX)
def test_uc13_ac2_policy_fragment_via_htmx(client):
    _assert_htmx_page(client, INFO_PAGES[1], (
        f"{POLICY}#thanh-toan", f"{POLICY}#giao-hang", f"{POLICY}#doi-tra",
    ))


# UC-13 AC-3: Xem trang FAQ qua liên kết Footer (HTMX)
def test_uc13_ac3_faq_fragment_via_htmx(client):
    _assert_htmx_page(client, INFO_PAGES[2], (FAQ,))


@pytest.mark.parametrize("path, heading, terms", INFO_PAGES, ids=["about", "policy", "faq"])
# UC-13 AC-4: Truy cập trực tiếp đường dẫn URL của trang thông tin (Full page reload)
def test_uc13_ac4_direct_url_renders_full_page(client, path, heading, terms):
    response = client.get(path)
    assert response.status_code == 200
    _assert_full_page(response.text)
    _assert_page_content(response.text, heading, terms)


# UC-13 AC-5: Đường dẫn trang không tồn tại qua request thông thường (HTTP 404)
def test_uc13_ac5_unknown_path_full_404(client):
    response = client.get(UNKNOWN_PATH, headers={"Accept": "text/html"})
    assert response.status_code == 404
    _assert_full_page(response.text)
    _assert_not_found_content(response.text)


# UC-13 AC-6: Đường dẫn trang không tồn tại qua request HTMX (HTTP 404)
def test_uc13_ac6_unknown_path_htmx_404_fragment(client):
    response = client.get(UNKNOWN_PATH, headers=HTMX_HEADERS)
    assert response.status_code == 404
    _assert_fragment(response.text)
    _assert_not_found_content(response.text)


@pytest.mark.parametrize("path", [ABOUT, POLICY, FAQ], ids=["about", "policy", "faq"])
@pytest.mark.parametrize("headers", [{}, HTMX_HEADERS], ids=["full", "htmx"])
# UC-13 AC-7: Kiểm tra HTTP response headers cho trang thông tin
def test_uc13_ac7_info_page_headers(client, path, headers):
    response = client.get(path, headers=headers)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "private, no-cache"
    assert "hx-request" in {value.strip().lower() for value in response.headers["Vary"].split(",")}
    assert "ETag" not in response.headers


# UC-13 AC-8: Không thay đổi dữ liệu nghiệp vụ
def test_uc13_ac8_viewing_does_not_change_business_data(pr25):
    guest = pr25.client()
    customer = pr25.client(pr25.customer())
    before = _business_snapshot(pr25)

    for visitor, expected_customer in ((guest, "0"), (customer, "1")):
        for path, _, _ in INFO_PAGES:
            response = visitor.get(path)
            assert response.status_code == 200
            assert f'data-is-customer="{expected_customer}"' in response.text
        assert _business_snapshot(pr25) == before


# UC-13 AC-10: Trang 404 dùng chung
def test_uc13_ac10_shared_storefront_404_shows_cart_badge(client, monkeypatch):
    from app.modules.identity.facade import AuthenticatedSession, Role, SessionPortal
    from app.modules.shopping.services import header_counts as shopping_service

    app = client.app
    actor = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    staff = AuthenticatedSession(uuid4(), uuid4(), Role.EMPLOYEE)
    sessions = {("customer", SessionPortal.STOREFRONT): actor, ("staff", SessionPortal.PORTAL): staff}
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(
        side_effect=lambda session_factory, token, portal: sessions.get((token, portal)),
    ))
    from app.modules.catalog.services import product_detail
    monkeypatch.setattr(product_detail, "get_product_detail", AsyncMock(return_value=None))
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value=None))
    counts = AsyncMock(return_value={"cart_count": 2, "wishlist_count": 0})
    monkeypatch.setattr(shopping_service, "get_header_counts", counts)
    client.cookies.set("storefront_session", "customer")
    client.cookies.set("portal_session", "staff")

    for path, title in (
        ("/khong-ton-tai", "Không tìm thấy trang"),
        ("/admin/khong-ton-tai", "Không tìm thấy trang"),
        ("/products/SP-9999", "Không tìm thấy sản phẩm"),
        ("/products/xxx", "Không tìm thấy sản phẩm"),
    ):
        counts.reset_mock()
        response = client.get(path, headers={"Accept": "text/html"})
        assert response.status_code == 404
        assert response.template.name == "storefront_not_found.html"
        _assert_full_page(response.text)
        assert f"<title>{title} | Sobie</title>" in response.text
        assert '<section class="store-wrap info-page"' in response.text
        assert re.search(r'<output\b[^>]*id="cart-count"(?![^>]*\bhidden\b)[^>]*>2</output>', response.text)
        counts.assert_awaited_once_with(app.state.session_factory, actor.account_key)

        counts.reset_mock()
        fragment = client.get(path, headers=HTMX_HEADERS)
        assert fragment.status_code == 404
        _assert_fragment(fragment.text)
        _assert_page_content(fragment.text, title, ())
        json_response = client.get(path, headers={"Accept": "application/json"})
        assert json_response.status_code == 404
        if not path.startswith("/products/"):
            assert json_response.json()["detail"]
        counts.assert_not_awaited()


# UC-13 AC-11: Xem trang bảng size
def test_uc13_ac11_size_guide_page(client):
    full_page = client.get(SIZE_GUIDE)
    fragment = client.get(SIZE_GUIDE, headers=HTMX_HEADERS)
    for response in (full_page, fragment):
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "private, no-cache"
        assert response.headers["Vary"] == "HX-Request"
        assert "ETag" not in response.headers
        _assert_page_content(response.text, "Bảng size SOBIE", ())
        for tab in ("Nữ", "Nam", "Trẻ em", "Chân vịt và giày"):
            assert re.search(rf'<button\b[^>]*role="tab"[^>]*>{tab}</button>', response.text)
        assert re.search(r'<th scope="row">2XL</th>\s*<td>132–140</td>', response.text)
        size_guide = re.search(r'<div class="size-guide"[^>]*>.*?</article>', response.text, re.S)
        assert size_guide is not None
        assert "Chân vịt" in size_guide[0] and "Giày đi biển" in size_guide[0]
        assert "Nón" not in size_guide[0]
    _assert_full_page(full_page.text)
    _assert_fragment(fragment.text)
