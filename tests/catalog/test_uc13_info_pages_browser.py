import re
from contextlib import contextmanager

import pytest
from playwright.sync_api import Page, expect, sync_playwright


ABOUT = "/api/v1/about"
POLICY = "/api/v1/policy"
FAQ = "/api/v1/faq"
UNKNOWN = "/api/v1/khong-ton-tai"
CHECKOUT = "/api/v1/ordering/checkout"
LOGIN = "/api/v1/identity/login"
LOGOUT = "/api/v1/identity/logout"


@pytest.fixture
def open_edge(browser_type_launch_args):
    # Scope Playwright's sync event loop to browser actions so pr25 can use asyncio.Runner.
    @contextmanager
    def open_page():
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(**(browser_type_launch_args | {"channel": "msedge"}))
            try:
                yield browser.new_page()
            finally:
                browser.close()

    return open_page


def _open_storefront(page: Page, url: str) -> None:
    response = page.goto(url, wait_until="domcontentloaded")
    assert response is not None and response.status == 200
    assert page.evaluate("typeof window.htmx?.ajax === 'function'"), "HTMX did not load from the CDN."


def _click_footer_link(page: Page, url: str, label: str, title: str) -> None:
    footer = page.get_by_role("contentinfo")
    with page.expect_response(url) as pending:
        footer.get_by_role("link", name=label, exact=True).click()
    response = pending.value
    assert response.status == 200
    assert response.request.method == "GET"
    assert response.request.header_value("HX-Request") == "true"
    expect(page).to_have_url(url)
    expect(page.locator("#main-content h1")).to_have_text(title)


def _check_footer_navigation(page: Page, origin: str, path: str, label: str, title: str) -> None:
    _open_storefront(page, origin + "/")
    assert page.evaluate("""() => {
        window.uc13Layout = {
            header: document.querySelector('.store-header'),
            footer: document.querySelector('.store-footer'),
        };
        return Boolean(window.uc13Layout.header && window.uc13Layout.footer);
    }""")
    _click_footer_link(page, origin + path, label, title)
    assert page.evaluate("""() =>
        window.uc13Layout?.header === document.querySelector('.store-header') &&
        window.uc13Layout?.footer === document.querySelector('.store-footer')
    """)


# UC-13 AC-1: Xem trang Giới thiệu qua liên kết Footer (HTMX)
def test_uc13_ac1_footer_about_htmx(live_server, open_edge):
    with open_edge() as page:
        _check_footer_navigation(page, live_server, ABOUT, "Giới thiệu", "Giới thiệu")


# UC-13 AC-2: Xem trang Chính sách qua liên kết Footer (HTMX)
def test_uc13_ac2_footer_policy_htmx(live_server, open_edge):
    with open_edge() as page:
        _check_footer_navigation(page, live_server, POLICY, "Thanh toán", "Chính sách")


# UC-13 AC-3: Xem trang FAQ qua liên kết Footer (HTMX)
def test_uc13_ac3_footer_faq_htmx(live_server, open_edge):
    with open_edge() as page:
        _check_footer_navigation(page, live_server, FAQ, "Câu hỏi thường gặp", "Câu hỏi thường gặp")


# UC-13 AC-6: Đường dẫn trang không tồn tại qua request HTMX (HTTP 404)
def test_uc13_ac6_htmx_404_swaps_into_main_content(live_server, open_edge):
    with open_edge() as page:
        _open_storefront(page, live_server + ABOUT)
        with page.expect_response(live_server + UNKNOWN) as pending:
            page.evaluate("""path => {
                htmx.ajax('GET', path, {target: '#main-content'});
            }""", UNKNOWN)
        assert pending.value.status == 404
        main = page.locator("#main-content")
        expect(main.get_by_role("heading", name="Không tìm thấy trang")).to_be_visible()
        main.get_by_role("link", name="Về trang chủ", exact=True).click()
        expect(page).to_have_url(live_server + "/")


# UC-13 AC-9: Back sau đăng xuất không khôi phục DOM của phiên cũ
def test_uc13_ac9_back_after_logout_does_not_restore_checkout(live_server, pr25, open_edge):
    account = pr25.customer()
    product = pr25.product(variants=(("M", 350_000, 5, "ACTIVE"),))
    name = "Khách UC13 Kiểm thử"
    address = "1313 Đường UC13 Kiểm thử"
    phone = f"09{account.key.int % 100_000_000:08d}"
    private_values = (name, address, phone, account.email, product.name)
    pr25.sql("""
        UPDATE identity.account
        SET account_name = $2, account_house_number = $3,
            account_phone_number = $4, account_ward = 'Phường Bến Thành',
            account_city = 'Thành phố Hồ Chí Minh', account_date_of_birth = DATE '1990-01-01'
        WHERE account_key = $1
    """, account.key, name, address, phone)
    pr25.sql("""
        INSERT INTO shopping.cart_item (cart_item_cart_key, cart_item_variant_key)
        SELECT cart_key, $2 FROM shopping.cart WHERE cart_account_key = $1
    """, account.key, product.sizes["M"])
    session_token = pr25.client(account).cookies["storefront_session"]
    checkout_url = live_server + CHECKOUT
    faq_url = live_server + FAQ
    with open_edge() as page:
        page.context.add_cookies([{
            "name": "storefront_session",
            "value": session_token,
            "url": live_server,
            "httpOnly": True,
            "sameSite": "Lax",
        }])
        _open_storefront(page, checkout_url)
        expect(page.locator('[hx-history="false"]').first).to_be_attached()
        assert page.evaluate("window.htmx.config.historyRestoreAsHxRequest") is False
        shipping_name = page.get_by_role("textbox", name="Tên người nhận", exact=True)
        expect(shipping_name).to_have_value("")
        page.get_by_role("button", name="Sử dụng thông tin hồ sơ", exact=True).click()
        expect(shipping_name).to_have_value(name)
        expect(page.get_by_role("textbox", name="Số nhà, tên đường", exact=True)).to_have_value(address)
        expect(page.locator(".co-line__name")).to_have_text(product.name)

        _click_footer_link(page, faq_url, "Câu hỏi thường gặp", "Câu hỏi thường gặp")
        history = page.evaluate("localStorage.getItem('htmx-history-cache')") or ""
        assert all(value not in history for value in private_values), history

        header = page.get_by_role("banner")
        header.locator("summary[aria-label='Tài khoản']").click()
        with page.expect_response(live_server + LOGOUT) as pending:
            header.get_by_role("button", name="Đăng xuất", exact=True).click()
        logout = pending.value
        assert logout.request.method == "POST"
        assert logout.status == 303
        expect(page).to_have_url(live_server + "/")

        page.go_back(wait_until="domcontentloaded")
        expect(page).to_have_url(faq_url)
        expect(page.locator("#main-content h1")).to_have_text("Câu hỏi thường gặp")
        with page.expect_response(checkout_url) as pending:
            page.go_back(wait_until="domcontentloaded")
        restored = pending.value
        assert restored.request.method == "GET"
        assert restored.request.resource_type == "document"
        assert restored.request.header_value("HX-Request") is None
        assert restored.status == 303
        expect(page).to_have_url(re.compile(re.escape(live_server + LOGIN) + r"\?return_url="))
        expect(page.get_by_role("heading", name="ĐĂNG NHẬP", exact=True)).to_be_visible()
        expect(page.locator(".co-page")).to_have_count(0)
        html = page.content()
        assert all(value not in html for value in private_values)
