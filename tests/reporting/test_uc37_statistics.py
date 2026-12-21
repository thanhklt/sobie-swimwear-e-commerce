import re
from datetime import UTC, datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.modules.ordering.services import checkout as ordering
from app.modules.reporting.schemas import QuarterTopEntry, ReportPeriod

STATISTICS_PATH = "/portal/reporting/statistics"
DELIVERED_AT = datetime(2026, 11, 20, 10, tzinfo=UTC)
SHIPPING = {
    "name": "Khách", "phone": "0900000000", "house_number": "1",
    "ward": "Phường", "city": "TP.HCM",
}


@pytest.mark.parametrize("place_order", [ordering.place_cod_order, ordering.place_qr_order])
def test_uc37_ac12_statistics_uses_net_checkout_revenue(reporting_db, place_order):
    client, data = reporting_db
    session_factory = data.session_factory
    data.sign_in(client, "employee")
    first, _ = data.product("Giá gốc cao hơn", sell_price=200_000)
    second, _ = data.product("Doanh thu cao hơn", sell_price=150_007)
    third, _ = data.product("Dòng cần làm tròn", sell_price=50_000)
    product_key = data._value("SELECT variant_product_key FROM catalog.variant WHERE variant_key = $1", first)
    data.add_to_cart((first, 1), (second, 1), (third, 1))
    customer = data.account("customer")

    campaign_key = data._value(
        """
        INSERT INTO promotion.campaign (
            campaign_id, campaign_name, campaign_budget_amount, campaign_start_date, campaign_end_date
        )
        VALUES ('CD-0001', 'Chiến dịch thống kê UC-37', 10000000, now() - interval '1 day', now() + interval '1 day')
        RETURNING campaign_key
        """
    )
    data._execute(
        """
        WITH promotion_row AS (
            INSERT INTO promotion.promotion (promotion_id, promotion_campaign_key, promotion_type)
            VALUES ('KM-0001', $2, 'PRODUCT') RETURNING promotion_key
        )
        INSERT INTO promotion.product_promotion (
            promotion_key, product_promotion_product_key, product_promotion_discount_percentage
        )
        SELECT promotion_key, $1, 75 FROM promotion_row
        """,
        product_key,
        campaign_key,
    )
    data._execute(
        """
        WITH promotion_row AS (
            INSERT INTO promotion.promotion (
                promotion_id, promotion_campaign_key, promotion_type, promotion_quantity
            )
            VALUES ('KM-0002', $1, 'CODE', 10)
            RETURNING promotion_key
        )
        INSERT INTO promotion.code_promotion (
            promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price
        )
        SELECT promotion_key, 'STATS10', 10, 0 FROM promotion_row
        """,
        campaign_key,
    )
    async def place_from_quote():
        quote = await ordering.build_checkout_quote(session_factory, customer, voucher_code="STATS10")
        assert (quote["subtotal"], quote["discount_amount"], quote["selected_source"]) == (250_007, 25_001, "CODE")
        return await place_order(
            session_factory, account_key=customer, shipping=SHIPPING, voucher_code="STATS10",
            previous_quote={
                "subtotal": quote["subtotal"], "selected_discount": quote["discount_amount"],
                "selected_source": quote["selected_source"], "quote_token": quote["quote_token"],
            },
        )

    order = data.portal.call(place_from_quote)
    order_key = order["order_key"]
    data._execute(
        """
        UPDATE ordering."order" SET order_status = 'DELIVERED' WHERE order_key = $1
        """,
        order_key,
    )
    data._execute(
        """
        INSERT INTO ordering.order_status_history (order_status_history_order_key,
            order_status_history_to_value, order_status_history_source, order_status_history_changed_time)
        VALUES ($1, 'DELIVERED', 'SHIPPING_SIMULATOR', $2)
        """,
        order_key, DELIVERED_AT,
    )

    response = client.get(STATISTICS_PATH, params={"year": 2026})
    assert response.status_code == 200
    stats = response.context["stats"]
    assert [row.name for row in stats.top_products] == [
        "Doanh thu cao hơn",
        "Giá gốc cao hơn",
        "Dòng cần làm tròn",
    ]
    assert stats.top_products[0].quarters == (0, 0, 0, 135_006)
    assert sorted(row.total for row in stats.top_products[1:]) == [45_000, 45_000]
    assert stats.quarter_totals == (0, 0, 0, 225_006)
    q4 = stats.quarter_top_products[3]
    assert [(entry.name, entry.amount) for entry in q4] == [
        ("Doanh thu cao hơn", 135_006),
        ("Giá gốc cao hơn", 45_000),
        ("Dòng cần làm tròn", 45_000),
    ]
    assert q4[1].code < q4[2].code
    assert sum(row.total for row in stats.top_products) == data._value(
        'SELECT order_total_price - order_shipping_fee FROM ordering."order" WHERE order_key = $1',
        order_key,
    )


def test_uc37_ac13_annual_chart_places_losses_below_zero(reporting_db, monkeypatch):
    from app.modules.reporting.routers import portal_statistics as routes

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return DELIVERED_AT.astimezone(tz)

    monkeypatch.setattr(routes, "datetime", FixedClock)
    client, data = reporting_db
    data.sign_in(client, "employee")
    _add_annual_profit_examples(data)

    response = client.get(STATISTICS_PATH)
    assert response.status_code == 200
    profits = [bar["series"][2] for bar in response.context["annual_bars"]]
    assert [point["negative"] for point in profits] == [True, False, False]
    assert [point["vnd"] for point in profits] == ["-20.000 ₫", "0 ₫", "20.000 ₫"]
    assert profits[0]["pct"] != "0" and profits[1]["pct"] == "0" and profits[2]["pct"] != "0"
    assert response.context["annual_zero_pct"] != "0"
    assert 'bar-fill--negative' in response.text
    assert any(tick.startswith("-") for tick in response.context["annual_ticks"])


def test_uc37_ac14_statistics_accepts_last_year_and_retargets_invalid_filter(reporting_db):
    client, data = reporting_db
    data.sign_in(client, "employee")
    response = client.get(STATISTICS_PATH, params={"year": 9999})
    assert response.status_code == 200
    assert response.context["stats"].year == 9999
    assert len(response.context["year_options"]) <= 6
    assert ReportPeriod.quarter_bounds(9999)[-1][1] == datetime(9999, 12, 31, 17, tzinfo=UTC)
    for invalid in ("10000", "2_026"):
        response = client.get(
            STATISTICS_PATH,
            params={"year": invalid, "previous_year": 9999},
            headers={"HX-Request": "true", "HX-Target": "statistics-results"},
        )
        assert response.status_code == 400
        assert response.headers["HX-Retarget"] == "#statistics-errors"
        assert "stats" not in response.context


# UC-37 AC-15: Top 5 sản phẩm theo từng quý
def test_uc37_ac15_statistics_ranks_each_quarter_and_totals_all_products(reporting_db):
    client, data = reporting_db
    data.sign_in(client, "employee")
    q1_date = DELIVERED_AT.replace(month=2)
    q2_date = DELIVERED_AT.replace(month=5)
    q1_variants = []
    q1_entries = []
    for rank, amount in enumerate(range(600_000, 0, -100_000), start=1):
        name = f"Mẫu đầu năm {rank}"
        variant, sku = data.product(name)
        data.order(
            "DELIVERED", q1_date, delivered_at=q1_date,
            lines=[(variant, 1, 90_000)], subtotal=amount, unit_price=amount,
        )
        q1_variants.append(variant)
        q1_entries.append(QuarterTopEntry(sku.removesuffix("-M"), name, amount))

    q2_entries = []
    for index, amount in ((5, 90_000), (4, 40_000)):
        data.order(
            "DELIVERED", q2_date, delivered_at=q2_date,
            lines=[(q1_variants[index], 1, 90_000)], subtotal=amount,
        )
        source = q1_entries[index]
        q2_entries.append(QuarterTopEntry(source.code, source.name, amount))

    q4_entries = []
    for rank in range(1, 6):
        name = f"Mẫu cuối năm {rank}"
        variant, sku = data.product(name)
        data.order(
            "DELIVERED", DELIVERED_AT, delivered_at=DELIVERED_AT,
            lines=[(variant, 1, 90_000)], subtotal=1_000_000, unit_price=1_000_000,
        )
        q4_entries.append(QuarterTopEntry(sku.removesuffix("-M"), name, 1_000_000))

    response = client.get(STATISTICS_PATH, params={"year": 2026})

    assert response.status_code == 200
    stats = response.context["stats"]
    expected_quarters = (q1_entries[:5], q2_entries, [], q4_entries)
    assert stats.quarter_top_products == expected_quarters
    assert q2_entries[0].code not in {row.code for row in stats.top_products}
    assert response.context["quarter_ticks"] == ("1", "0,8", "0,6", "0,4", "0,2", "0")

    groups = response.context["quarter_groups"]
    assert [group["label"] for group in groups] == ["Quý 1", "Quý 2", "Quý 3", "Quý 4"]
    assert [group["empty"] for group in groups] == [False, False, True, False]
    for group, entries in zip(groups, expected_quarters, strict=True):
        assert [(bar["rank"], bar["code"], bar["name"]) for bar in group["bars"]] == [
            (rank, entry.code, entry.name) for rank, entry in enumerate(entries, start=1)
        ]
    q1_colors = [bar["color"] for bar in groups[0]["bars"]]
    assert len(set(q1_colors)) == 5
    assert [bar["color"] for bar in groups[1]["bars"]] == q1_colors[:2]
    assert groups[1]["bars"][0]["vnd"] == "90.000 ₫"
    assert (
        'data-tip-title="Quý 2 · Hạng 1" data-tip-name="Mẫu đầu năm 6" '
        'data-tip-value="90.000 ₫" aria-label="Quý 2 · Hạng 1 · Mẫu đầu năm 6: 90.000 ₫"'
    ) in response.text
    assert "Chưa có doanh thu" in response.text


def _add_annual_profit_examples(data):
    variant, _ = data.product("Sản phẩm thử")
    for year, revenue in ((2024, 80_000), (2025, 100_000), (2026, 120_000)):
        delivered = DELIVERED_AT.replace(year=year)
        data.order("DELIVERED", delivered, delivered_at=delivered,
                   lines=[(variant, 1, 100_000)], subtotal=revenue)


# UC-37 AC-16: Xuất Excel bảng Thống kê theo bộ lọc hiện tại
def test_uc37_ac16_exports_left_tables_to_excel(reporting_db, monkeypatch):
    from app.modules.reporting.routers import portal_statistics as routes

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return DELIVERED_AT.astimezone(tz)

    monkeypatch.setattr(routes, "datetime", FixedClock)
    client, data = reporting_db
    data.sign_in(client, "employee")
    _add_annual_profit_examples(data)
    q2_date = DELIVERED_AT.replace(month=5)
    variant, _ = data.product("=Mẫu quý 2")
    data.order("DELIVERED", q2_date, delivered_at=q2_date,
               lines=[(variant, 1, 50_000)], subtotal=90_000)

    export_path = f"{STATISTICS_PATH}/export"
    default_filename = "thong-ke-2026-san-pham-theo-quy-top10.xlsx"
    page = client.get(STATISTICS_PATH, params={"year": 2026})
    assert page.status_code == 200
    stats = page.context["stats"]
    [link] = re.findall(r'<a id="statistics-export"[^>]*>', page.text)
    assert f'href="{export_path}?year=2026&amp;group_by=product&amp;limit=10&amp;period_type=quarter"' in link or (
        f'href="{export_path}?year=2026&group_by=product&limit=10&period_type=quarter"' in link
    )
    assert f'download="{default_filename}"' in link
    assert f'data-filename="{default_filename}"' in link
    assert "hx-swap-oob" not in link

    response = client.get(export_path, params={"year": 2026})
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert response.headers["Content-Disposition"] == f'attachment; filename="{default_filename}"'
    assert response.headers["Cache-Control"] == "no-store"

    workbook = load_workbook(BytesIO(response.content))
    assert workbook.sheetnames == ["Thống kê 2026"]
    sheet = workbook.active
    assert sheet["A1"].value == "Thống kê năm 2026 · Sobie Swimwear"
    assert sheet["A2"].value == "Xuất lúc 20/11/2026 17:00 (giờ Việt Nam)"
    assert sheet["A3"].value == "Thu, chi và lợi nhuận (3 năm gần nhất)"
    assert tuple(cell.value for cell in sheet[4][:4]) == ("Chỉ tiêu", 2024, 2025, 2026)
    for row, (label, attribute) in zip(sheet[5:7], (
        ("Tổng thu", "revenue"), ("Tổng chi", "expense"), ("Lợi nhuận ròng", "net_profit"),
    ), strict=True):
        assert row[0].value == label
        assert tuple(cell.value for cell in row[1:4]) == tuple(
            getattr(summary, attribute) for summary in stats.annual_summaries
        )
        assert all(type(cell.value) is int and cell.number_format == '#,##0 "đ"' for cell in row[1:4])
        assert row[0].border.left.style == "medium"

    assert all(cell.value is None for cell in sheet[8])
    assert sheet["A9"].value == "Top 10 sản phẩm theo doanh thu · Năm 2026"
    assert tuple(cell.value for cell in sheet[10][:8]) == (
        "Hạng", "Mã SP", "Sản phẩm", "Quý 1", "Quý 2", "Quý 3", "Quý 4", "Tổng cộng",
    )
    total_row = 11 + len(stats.top_products)
    for rank, product in enumerate(stats.top_products, start=1):
        row = sheet[10 + rank]
        assert tuple(cell.value for cell in row[:8]) == (
            rank, product.code, product.name, *product.quarters, product.total,
        )
        assert row[1].data_type == row[2].data_type == "s"
        assert all(type(cell.value) is int and cell.number_format == '#,##0 "đ"' for cell in row[3:8])
    row = sheet[total_row]
    assert tuple(cell.value for cell in row[:8]) == (
        "Tổng doanh thu trong kỳ", None, None, *stats.quarter_totals, sum(stats.quarter_totals),
    )
    assert row[0].font.bold
    assert all(type(cell.value) is int and cell.number_format == '#,##0 "đ"' for cell in row[3:8])
    assert (sheet.max_row, sheet.max_column) == (total_row, 8)
    assert "Top 5 sản phẩm theo quý" not in str(tuple(sheet.values))

    for target in ("statistics-results", "main-content"):
        fragment = client.get(
            STATISTICS_PATH,
            params={"year": 2023},
            headers={"HX-Request": "true", "HX-Target": target},
        )
        assert fragment.status_code == 200
        [link] = re.findall(r'<a id="statistics-export"[^>]*>', fragment.text)
        expected_2023 = "thong-ke-2023-san-pham-theo-quy-top10.xlsx"
        assert "year=2023" in link and "group_by=product" in link
        assert f'download="{expected_2023}"' in link
        assert f'data-filename="{expected_2023}"' in link
        assert ('hx-swap-oob="true"' in link) == (target == "statistics-results")

    monthly_params = {
        "year": 2026,
        "group_by": "staff",
        "limit": "20",
        "period_type": "month",
        "month_count": "3",
        "start_month": "10",
    }
    monthly_export = client.get(export_path, params=monthly_params)
    assert monthly_export.status_code == 200
    assert monthly_export.headers["Content-Disposition"] == (
        'attachment; filename="thong-ke-2026-nhan-vien-T10-T12-top20.xlsx"'
    )
    monthly_sheet = load_workbook(BytesIO(monthly_export.content)).active
    assert monthly_sheet["A9"].value == "Top 20 nhân viên phụ trách theo tháng (T10 – T12/2026)"
    assert tuple(cell.value for cell in monthly_sheet[10][:7]) == (
        "Hạng", "Mã NV", "Nhân viên phụ trách", "T10", "T11", "T12", "Tổng cộng",
    )

    yearly_params = {"year": 2024, "group_by": "customer", "limit": "all", "period_type": "year"}
    yearly_export = client.get(export_path, params=yearly_params)
    assert yearly_export.status_code == 200
    assert yearly_export.headers["Content-Disposition"] == (
        'attachment; filename="thong-ke-2026-khach-hang-theo-nam-tat-ca.xlsx"'
    )
    yearly_sheet = load_workbook(BytesIO(yearly_export.content)).active
    assert yearly_sheet["A9"].value == "Tất cả khách hàng năm 2026"
    assert tuple(cell.value for cell in yearly_sheet[10][:5]) == (
        "Hạng", "Mã KH", "Khách hàng", "Doanh thu 2026", "Tỷ trọng",
    )
    assert yearly_sheet.cell(yearly_sheet.max_row, 1).value == "Tổng doanh thu năm 2026"
    assert yearly_sheet.cell(yearly_sheet.max_row, 5).value == "100.0%"
    assert yearly_sheet.cell(yearly_sheet.max_row, 5).data_type == "s"

    invalid_export = client.get(export_path, params={"period_type": "month", "month_count": "6", "start_month": "10"})
    assert invalid_export.status_code == 400

    empty_export = client.get(export_path, params={"year": 2023})
    assert empty_export.status_code == 200
    empty_sheet = load_workbook(BytesIO(empty_export.content)).active
    assert empty_sheet["A9"].value == "Top 10 sản phẩm theo doanh thu · Năm 2023"
    assert empty_sheet["A10"].value == "Chưa có dữ liệu giao thành công trong năm 2023."
    assert empty_sheet.max_row == 10


# UC-37 AC-17: Tooltip số tiền chính xác
def test_uc37_ac17_chart_bars_carry_exact_tooltip_values(reporting_db, monkeypatch):
    from app.modules.reporting.routers import portal_statistics as routes

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return DELIVERED_AT.astimezone(tz)

    monkeypatch.setattr(routes, "datetime", FixedClock)
    client, data = reporting_db
    data.sign_in(client, "employee")
    _add_annual_profit_examples(data)

    response = client.get(STATISTICS_PATH, params={"year": 2026})
    assert response.status_code == 200
    bars = re.findall(r'<div class="bar-col"[^>]*>', response.text)
    assert len(bars) == 10
    assert all('tabindex="0"' in bar for bar in bars)
    for year, value in ((2024, "-20.000 ₫"), (2025, "0 ₫"), (2026, "20.000 ₫")):
        assert any(
            f'data-tip-title="{year} · Lợi nhuận ròng" data-tip-value="{value}" '
            f'aria-label="{year} · Lợi nhuận ròng: {value}"' in bar
            for bar in bars
        )
    assert (
        'data-tip-title="Quý 4 · Hạng 1" data-tip-name="Sản phẩm thử" '
        'data-tip-value="120.000 ₫" aria-label="Quý 4 · Hạng 1 · Sản phẩm thử: 120.000 ₫"'
    ) in bars[-1]
    assert not any(" title=" in bar for bar in re.findall(r'<div class="bar-fill[^>]*>', response.text))
    assert response.text.count('class="chart-tooltip" role="tooltip" hidden') == 2


# UC-37 AC-18, AC-16
@pytest.mark.parametrize("group", ["product", "staff", "customer"])
def test_yearly_limit_only_changes_visible_rows(reporting_db, monkeypatch, group):
    from app.modules.reporting.services import statistics as service

    client, data = reporting_db
    data.sign_in(client, "employee")
    amounts = {str(i): [i * 1000] for i in range(1, 26)}

    async def grouped(db, buckets, group_by):
        assert group_by == group and len(buckets) == 1
        return amounts, {key: key for key in amounts}

    monkeypatch.setattr(service, "_collect_grouped_revenues", grouped)
    for limit, count, subtotal, share in (
        ("10", 10, 205000, "63.1%"), ("20", 20, 310000, "95.4%"), ("all", 25, 325000, "100.0%"),
    ):
        params = {"period_type": "year", "group_by": group, "limit": limit}
        page = client.get(STATISTICS_PATH, params=params)
        stats = page.context["period_stats"]
        assert stats.grand_total == 325000
        assert stats.column_totals == (325000,)
        assert len(stats.rows) == count
        assert str(stats.rows[0].share_percent) == "7.7"
        slices = page.context["pie_chart"]["slices"]
        assert "325.000 đ</text>" in page.text
        assert page.text.count('class="pie-pct-label"') == 6
        assert len(slices) == 6 and slices[-1]["vnd"] == "210.000 ₫"
        assert slices[-1]["name"].startswith("20 ")
        assert ("Tổng Top" in page.text) == (count < 25)
        export = client.get(STATISTICS_PATH + "/export", params=params)
        sheet = load_workbook(BytesIO(export.content)).active
        assert sheet.max_row == 11 + count + int(count < 25)
        assert sheet["E11"].value == "7.7%"
        assert tuple(c.value for c in sheet[sheet.max_row][3:]) == (325000, "100.0%")
        if count < 25:
            row = sheet[sheet.max_row - 1]
            assert (row[0].value, row[3].value, row[4].value) == (f"Tổng Top {limit}", subtotal, share)



def test_yearly_boundaries(reporting_db, monkeypatch):
    from app.modules.reporting.services import statistics as service

    client, data = reporting_db
    data.sign_in(client, "employee")
    amounts = {}

    async def grouped(db, buckets, group_by):
        return amounts, {key: key for key in amounts}

    monkeypatch.setattr(service, "_collect_grouped_revenues", grouped)
    for count, amount in [(0, 0), (1, 0), (1, 1), (5, 1), (10, 1), (20, 1), (21, 1)]:
        amounts = {str(i): [amount] for i in range(count)}
        limit = 10 if count <= 10 else 20
        params = {"period_type": "year", "limit": str(limit)}
        page = client.get(STATISTICS_PATH, params=params)
        stats = page.context["period_stats"]
        assert stats.grand_total == count * amount
        assert (stats.visible_total is not None) == (count > limit)
        assert len(page.context["pie_chart"]["slices"]) == min(count, 6) * amount
        if count == 21:
            assert page.text.count('class="pie-pct-label"') == 1
            assert page.text.count('class="pie-legend-row"') == 6
        if count and not amount:
            assert stats.total_share_text == "—"
            export = client.get(STATISTICS_PATH + "/export", params=params)
            sheet = load_workbook(BytesIO(export.content)).active
            assert sheet["E11"].value == sheet["E12"].value == "—"
