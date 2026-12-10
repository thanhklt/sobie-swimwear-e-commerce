"""Ca nghiệm thu HTTP của UC-37, sử dụng dữ liệu PostgreSQL thực.

AC-4 và AC-6 sử dụng ngưỡng tồn kho 5 theo dữ liệu nghiệm thu của UC-37.
"""

from datetime import UTC, datetime, timedelta

import pytest

NOVEMBER = ("2026-11-01", "2026-11-30")
DECEMBER = ("2026-12-01", "2026-12-31")
IN_NOVEMBER = datetime(2026, 11, 20, 10, tzinfo=UTC)


def _request_dashboard(client, path, period, *, htmx=False, previous_period=None):
    from_date, to_date = period
    params = {
        name: value
        for name, value in (("from_date", from_date), ("to_date", to_date))
        if value is not None
    }
    if previous_period:
        params["previous_start_date"], params["previous_end_date"] = previous_period
    return client.get(
        path,
        params=params,
        headers={"HX-Request": "true"} if htmx else None,
        follow_redirects=False,
    )


def _dashboard(response, *, status_code=200):
    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("text/html")
    view = response.context["dashboard"]
    return {
        "revenue": view.revenue,
        "gross_profit": view.gross_profit,
        "orders_by_status": view.orders_by_status,
        "top_products": [
            (product.name, product.quantity) for product in view.top_products
        ],
        "low_stock": [(variant.sku, variant.quantity) for variant in view.low_stock],
        "purchase_totals": [
            (supplier.supplier_code, supplier.supplier_name, supplier.amount)
            for supplier in view.purchase_totals
        ],
    }


@pytest.fixture
def employee_dashboard(dashboard_db, dashboard_path):
    client, data = dashboard_db
    data.sign_in(client, "employee")
    return client, data, dashboard_path


# UC-37 Xem dashboard — AC-1: Doanh thu và lợi nhuận gộp
def test_uc37_ac1_revenue_and_gross_profit(employee_dashboard):
    client, data, path = employee_dashboard
    variant, _ = data.product("Áo bơi A")
    data.order(
        "DELIVERED",
        IN_NOVEMBER,
        delivered_at=IN_NOVEMBER,
        lines=[(variant, 2, 120_000)],
        subtotal=400_000,
        discount=50_000,
        unit_price=225_000,
    )
    data.order(
        "CANCELLED",
        IN_NOVEMBER,
        lines=[(variant, 1, 120_000)],
        subtotal=300_000,
        unit_price=300_000,
    )

    response = _request_dashboard(client, path, NOVEMBER)
    report = _dashboard(response)

    assert report["revenue"] == 400_000
    assert report["gross_profit"] == 160_000
    assert 'name="from_date"' in response.text and 'name="to_date"' in response.text
    assert "400.000" in response.text and "160.000" in response.text


# UC-34 AC-1–AC-3 và UC-37 AC-1 — Luồng từ nhập hàng đến lợi nhuận trên dashboard.
@pytest.mark.parametrize(
    ("stock", "incoming", "unit_cost", "expected_cost"),
    [(2, 2, 210_000, 205_000), (0, 2, 210_000, 210_000), (1, 1, 200_001, 200_001)],
    ids=["weighted-average", "empty-stock", "round-half-up"],
)
def test_uc37_ac1_displays_cost_captured_at_checkout(
    employee_dashboard, monkeypatch, stock, incoming, unit_cost, expected_cost
):
    from app.database.engine import session_factory
    from app.modules.inventory import service as inventory
    from app.modules.ordering import service as ordering
    from unittest.mock import AsyncMock

    client, data, path = employee_dashboard
    variant, _ = data.product("Áo bơi A", stock=stock, cost_price=200_000, sell_price=300_000)
    supplier = data.supplier()
    first_receipt = data.receipt(
        supplier, variant, "DRAFT", incoming * unit_cost, IN_NOVEMBER, quantity=incoming
    )
    repricing_receipt = data.receipt(supplier, variant, "DRAFT", 300_000, IN_NOVEMBER)
    data.add_to_cart((variant, 1))
    account = data.account("customer")
    monkeypatch.setattr(inventory.catalog, "bump_catalog_version", AsyncMock())

    async def receive_and_sell():
        await inventory.confirm_receipt(first_receipt)
        with pytest.raises(inventory.InventoryError, match="Nháp"):
            await inventory.confirm_receipt(first_receipt)
        quote = await ordering.build_checkout_quote(session_factory, account)
        assert (quote["subtotal"], quote["discount_amount"], quote["selected_source"]) == (300_000, 0, "NONE")
        placed = await ordering.place_cod_order(
            session_factory,
            account_key=account,
            shipping={"name": "Khách", "phone": "0900000000", "house_number": "1", "ward": "Phường", "city": "TP.HCM"},
            previous_quote={
                "subtotal": quote["subtotal"], "selected_discount": quote["discount_amount"],
                "selected_source": quote["selected_source"], "quote_token": quote["quote_token"],
            },
        )
        await inventory.confirm_receipt(repricing_receipt)
        return placed["order_key"]

    order = data.portal.call(receive_and_sell)
    data._execute(
        """
        WITH delivered AS (
            UPDATE ordering."order" SET order_status = 'DELIVERED'
            WHERE order_key = $1 RETURNING order_key
        )
        INSERT INTO ordering.order_status_history (order_status_history_order_key,
            order_status_history_to_value, order_status_history_source, order_status_history_changed_time)
        SELECT order_key, 'DELIVERED', 'SHIPPING_SIMULATOR', $2 FROM delivered
        """,
        order,
        IN_NOVEMBER,
    )
    assert data._value(
        "SELECT variant_quantity FROM catalog.variant WHERE variant_key = $1", variant
    ) == stock + incoming
    assert data._value(
        "SELECT variant_cost_price FROM catalog.variant WHERE variant_key = $1", variant
    ) > expected_cost
    assert data._value(
        "SELECT order_detail_cost_price FROM ordering.order_detail WHERE order_detail_order_key = $1", order
    ) == expected_cost

    report = _dashboard(_request_dashboard(client, path, NOVEMBER))
    assert report["revenue"] == 300_000
    assert report["gross_profit"] == 300_000 - expected_cost


# UC-37 Xem dashboard — AC-2: Số đơn theo trạng thái
def test_uc37_ac2_order_count_by_status(employee_dashboard):
    client, data, path = employee_dashboard
    for _ in range(3):
        data.order("PENDING", IN_NOVEMBER)
    for _ in range(2):
        data.order("DELIVERED", IN_NOVEMBER, delivered_at=IN_NOVEMBER)
    data.order("CANCELLED", IN_NOVEMBER)
    data.order("CONFIRMED", datetime(2026, 10, 20, tzinfo=UTC))

    response = _request_dashboard(client, path, NOVEMBER)
    report = _dashboard(response)

    assert '<h2 id="status-title">Đơn theo trạng thái</h2>' in response.text
    nav = response.text.split('id="dashboard-nav"', 1)[1].split("</nav>", 1)[0]
    assert 'href="#tong-quan" data-report-link' in nav
    assert 'href="#ban-chay" data-report-link' in nav
    assert all(removed not in response.text for removed in ('href="#don-hang"', 'href="#ton-kho"', 'href="#nhap-hang"'))
    assert report["orders_by_status"] == {
        "PENDING": 3,
        "CONFIRMED": 0,
        "AWAITING_PICKUP": 0,
        "SHIPPING": 0,
        "DELIVERED": 2,
        "DELIVERY_FAILED": 0,
        "CANCELLED": 1,
    }


# UC-37 Xem dashboard — AC-3: Sản phẩm bán chạy
@pytest.mark.parametrize(
    ("sales", "expected"),
    [
        ([("A", 6), ("B", 8), ("C", 2)], [("B", 8), ("A", 6), ("C", 2)]),
        (
            list(zip("ABCDEFGHIJK", range(1, 12), strict=True)),
            list(zip("KJIHGFEDCB", range(11, 1, -1), strict=True)),
        ),
    ],
    ids=["three-products", "eleven-products"],
)
def test_uc37_ac3_bestsellers_sorted_and_limited(employee_dashboard, sales, expected):
    client, data, path = employee_dashboard
    lines = []
    for name, quantity in sales:
        product_status = "INACTIVE" if name == "B" else "ACTIVE"
        variant_key, _ = data.product(name, product_status=product_status)
        lines.append((variant_key, quantity, 120_000))
    data.order(
        "DELIVERED",
        IN_NOVEMBER,
        delivered_at=IN_NOVEMBER,
        lines=lines,
        subtotal=sum(quantity for _, quantity in sales) * 200_000,
    )

    response = _request_dashboard(client, path, NOVEMBER)
    assert _dashboard(response)["top_products"] == expected
    assert '<h2 id="bestsellers-title">Sản phẩm bán chạy</h2>' in response.text
    assert '<table aria-labelledby="bestsellers-title">' in response.text
    assert '>Số thứ tự</th>' in response.text
    assert response.text.count('class="rank-quantity"') == len(expected)


# UC-37 — AC-3: ảnh đại diện của sản phẩm bán chạy.
def test_uc37_ac3_ranking_shows_primary_product_image(employee_dashboard):
    client, data, path = employee_dashboard
    with_image, _ = data.product("Áo bơi A", product_status="INACTIVE")
    without_image, _ = data.product("Áo bơi B")
    primary = "/static/images/products/sp-0001-1.jpg"
    secondary = "/static/images/products/sp-0002-2.jpg"
    data.product_photo(with_image, 1, primary)
    data.product_photo(with_image, 2, secondary)
    data.order(
        "DELIVERED",
        IN_NOVEMBER,
        delivered_at=IN_NOVEMBER,
        lines=[(with_image, 2, 120_000), (without_image, 1, 120_000)],
        subtotal=600_000,
    )

    response = _request_dashboard(client, path, NOVEMBER)
    assert _dashboard(response)["top_products"] == [("Áo bơi A", 2), ("Áo bơi B", 1)]
    assert [item.image_url for item in response.context["dashboard"].top_products] == [
        primary,
        None,
    ]
    assert f'src="{primary}"' in response.text
    assert secondary not in response.text
    assert response.text.count('class="product-thumbnail-placeholder"') == 2

    image = client.get(primary)
    assert image.status_code == 200
    assert image.headers["Content-Type"] == "image/jpeg"


# UC-37 Xem dashboard — AC-4: Tồn kho thấp
def test_uc37_ac4_low_stock_includes_threshold(employee_dashboard):
    client, data, path = employee_dashboard
    variant_x, sku_x = data.product("X", stock=3)
    _, sku_y = data.product("Y", stock=5)
    data.product("Z", stock=6)
    thumbnail = "/static/images/products/sp-0001-1.jpg"
    data.product_photo(variant_x, 1, thumbnail)

    response = _request_dashboard(client, path, NOVEMBER)
    report = _dashboard(response)

    assert dict(report["low_stock"]) == {sku_x: 3, sku_y: 5}
    assert '<table aria-labelledby="stock-title">' in response.text
    assert [item.image_url for item in response.context["dashboard"].low_stock] == [thumbnail, None]
    assert f'src="{thumbnail}"' in response.text
    assert response.text.count('class="product-thumbnail-placeholder"') == 2


# UC-37 Xem dashboard — AC-5: Tiền nhập hàng theo nhà cung cấp
def test_uc37_ac5_purchase_totals_only_include_confirmed_receipts_created_in_period(
    employee_dashboard,
):
    client, data, path = employee_dashboard
    supplier = data.supplier()
    variant, _ = data.product("Áo bơi A")
    data.receipt(supplier, variant, "CONFIRMED", 3_000_000, IN_NOVEMBER)
    data.receipt(supplier, variant, "CONFIRMED", 2_000_000, IN_NOVEMBER)
    data.receipt(supplier, variant, "DRAFT", 1_000_000, IN_NOVEMBER)
    data.receipt(
        supplier, variant, "CONFIRMED", 2_000_000, datetime(2026, 10, 30, tzinfo=UTC)
    )

    response = _request_dashboard(client, path, NOVEMBER)
    report = _dashboard(response)

    assert report["purchase_totals"] == [("NCC-0001", "Nhà cung cấp X", 5_000_000)]
    assert '<table aria-labelledby="purchase-title">' in response.text
    assert '>Tổng tiền nhập</th>' in response.text


# UC-37 Xem dashboard — AC-6: Kỳ không có dữ liệu
def test_uc37_ac6_empty_period_still_reports_low_stock(employee_dashboard):
    client, data, path = employee_dashboard
    _, sku_x = data.product("X", stock=3)
    data.product("Y", stock=6)

    response = _request_dashboard(client, path, NOVEMBER)
    report = _dashboard(response)

    assert report["revenue"] == report["gross_profit"] == 0
    assert len(report["orders_by_status"]) == 7
    assert all(count == 0 for count in report["orders_by_status"].values())
    assert not report["top_products"]
    assert not report["purchase_totals"]
    assert dict(report["low_stock"]) == {sku_x: 3}
    assert sku_x in response.text
    assert "Chưa có sản phẩm giao thành công trong kỳ" in response.text


# UC-37 Xem dashboard — AC-7: Khoảng thời gian không hợp lệ
@pytest.mark.parametrize(
    "invalid_period",
    [
        ("2026-12-02", "2026-12-01"),
        ("2026-12-01", "2026-12-01"),
        ("2026-12-01", None),
        (None, "2026-12-31"),
        ("31/11/2026", "01/12/2026"),
    ],
    ids=["reversed-dates", "equal-dates", "missing-to", "missing-from", "invalid-date"],
)
def test_uc37_ac7_invalid_period_preserves_report(employee_dashboard, invalid_period):
    client, data, path = employee_dashboard
    variant, _ = data.product("Áo bơi A")
    data.order(
        "DELIVERED",
        IN_NOVEMBER,
        delivered_at=IN_NOVEMBER,
        lines=[(variant, 2, 120_000)],
        subtotal=400_000,
    )
    previous_result = _dashboard(_request_dashboard(client, path, NOVEMBER))
    assert previous_result["revenue"] == 400_000

    invalid = _request_dashboard(client, path, invalid_period, htmx=True)

    assert invalid.status_code == 400
    assert "ngày bắt đầu phải nhỏ hơn ngày kết thúc" in invalid.text.casefold()
    assert invalid.headers["HX-Retarget"] == "#dashboard-errors"
    assert "dashboard" not in invalid.context

    full_page = _request_dashboard(
        client, path, invalid_period, previous_period=NOVEMBER
    )
    assert "ngày bắt đầu phải nhỏ hơn ngày kết thúc" in full_page.text.casefold()
    assert _dashboard(full_page, status_code=400) == previous_result


# UC-37 AC-8 — Tổng quan, Thống kê và xuất Excel chỉ dành cho nhân viên.
@pytest.mark.parametrize("page", ["dashboard", "statistics", "statistics_export"])
@pytest.mark.parametrize(
    "role, denied_statuses", [("customer", {303, 401, 403}), ("admin", {403})]
)
def test_uc37_ac8_rejects_non_employee(
    dashboard_db, dashboard_path, page, role, denied_statuses
):
    client, data = dashboard_db
    data.sign_in(client, role)

    path = dashboard_path if page == "dashboard" else client.app.url_path_for(f"reporting_{page}")
    response = client.get(path, follow_redirects=False)

    assert response.status_code in denied_statuses
    context = getattr(response, "context", {})
    assert "dashboard" not in context
    assert "stats" not in context


# UC-37 Xem dashboard — AC-9: Ghi nhận theo ngày giao thành công
def test_uc37_ac9_delivery_date_sets_reporting_month(employee_dashboard):
    client, data, path = employee_dashboard
    variant, _ = data.product("A")
    # 18:00 UTC ngày 30/11 là 01:00 ngày 01/12 theo Asia/Ho_Chi_Minh.
    data.order(
        "DELIVERED",
        datetime(2026, 11, 30, 10, tzinfo=UTC),
        delivered_at=datetime(2026, 11, 30, 18, tzinfo=UTC),
        lines=[(variant, 2, 120_000)],
        subtotal=400_000,
    )

    november = _dashboard(_request_dashboard(client, path, NOVEMBER))
    december = _dashboard(_request_dashboard(client, path, DECEMBER))

    assert november["revenue"] == november["gross_profit"] == 0
    assert not november["top_products"]
    assert december["revenue"] == 400_000
    assert december["gross_profit"] == 160_000
    assert december["top_products"] == [("A", 2)]


# UC-37 AC-11 — Các kỳ nhanh lấy ngày địa phương và dùng đúng ranh giới kỳ lịch.
@pytest.mark.parametrize(
    ("utc_now", "expected"),
    [
        (
            datetime(2026, 11, 27, 17, 30, tzinfo=UTC),
            [
                ("2026-11-28", "2026-11-28"),
                ("2026-11-27", "2026-11-27"),
                ("2026-11-21", "2026-11-27"),
                ("2026-10-01", "2026-10-31"),
                ("2026-07-01", "2026-09-30"),
            ],
        ),
        (
            datetime(2026, 12, 31, 17, 30, tzinfo=UTC),
            [
                ("2027-01-01", "2027-01-01"),
                ("2026-12-31", "2026-12-31"),
                ("2026-12-25", "2026-12-31"),
                ("2026-12-01", "2026-12-31"),
                ("2026-10-01", "2026-12-31"),
            ],
        ),
        (
            datetime(2024, 2, 29, 17, 30, tzinfo=UTC),
            [
                ("2024-03-01", "2024-03-01"),
                ("2024-02-29", "2024-02-29"),
                ("2024-02-23", "2024-02-29"),
                ("2024-02-01", "2024-02-29"),
                ("2023-10-01", "2023-12-31"),
            ],
        ),
    ],
    ids=["local-date", "year-boundary", "leap-month"],
)
def test_uc37_ac11_renders_quick_period_options(employee_dashboard, monkeypatch, utc_now, expected):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return utc_now.astimezone(tz)

    monkeypatch.setattr("app.modules.reporting.router.datetime", FixedClock)
    client, data, path = employee_dashboard
    variant, _ = data.product("Áo bơi A")
    # 17:00 UTC là đầu ngày theo giờ Việt Nam.
    midnight = utc_now.replace(minute=0)
    for delivered_at, quantity in ((midnight, 2), (midnight - timedelta(seconds=1), 1)):
        data.order(
            "DELIVERED",
            delivered_at,
            delivered_at=delivered_at,
            lines=[(variant, quantity, 120_000)],
            subtotal=quantity * 200_000,
        )
    response = client.get(path)

    assert response.status_code == 200
    choices = response.context["quick_periods"]
    assert [label for label, _ in choices] == [
        "Hôm nay", "Hôm qua", "7 ngày trước", "Tháng trước", "Quý trước"
    ]
    assert ">Tháng hiện tại</a>" not in response.text
    assert [(choice.start_date.isoformat(), choice.end_date.isoformat()) for _, choice in choices] == expected
    for (label, period), (day, _), quantity in zip(choices[:2], expected[:2], [2, 1]):
        link = f"{path}?report_date={day}"
        assert f'href="{link}" hx-get="{link}"' in response.text
        daily = client.get(link)
        assert _dashboard(daily)["top_products"] == [("Áo bơi A", quantity)]
        assert daily.context["period"] == period
        assert f'href="{link}" hx-get="{link}"' in daily.text
        assert f'aria-current="true">{label}</a>' in daily.text
        invalid = _request_dashboard(client, path, (day, day), previous_period=(day, day))
        assert _dashboard(invalid, status_code=400) == _dashboard(daily)

    for start, end in expected[2:]:
        assert f'href="{path}?from_date={start}&amp;to_date={end}"' in response.text
