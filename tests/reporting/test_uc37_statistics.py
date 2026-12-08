from datetime import UTC, datetime

import pytest

from app.modules.ordering import service as ordering
from app.modules.reporting.schemas import ReportPeriod

STATISTICS_PATH = "/api/v1/reporting/staff/statistics"
DELIVERED_AT = datetime(2026, 11, 20, 10, tzinfo=UTC)
SHIPPING = {
    "name": "Khách", "phone": "0900000000", "house_number": "1",
    "ward": "Phường", "city": "TP.HCM",
}


@pytest.mark.parametrize("place_order", [ordering.place_cod_order, ordering.place_qr_order])
def test_uc37_ac12_statistics_uses_net_checkout_revenue(reporting_db, place_order):
    from app.database.engine import session_factory

    client, data = reporting_db
    data.sign_in(client, "employee")
    first, _ = data.product("Giá gốc cao hơn", sell_price=200_000)
    second, _ = data.product("Doanh thu cao hơn", sell_price=150_007)
    third, _ = data.product("Dòng cần làm tròn", sell_price=50_000)
    product_key = data._value("SELECT variant_product_key FROM catalog.variant WHERE variant_key = $1", first)
    data.add_to_cart((first, 1), (second, 1), (third, 1))
    customer = data.account("customer")

    data._execute(
        """
        WITH promotion_row AS (
            INSERT INTO promotion.promotion (promotion_id, promotion_type)
            VALUES ('KM-0001', 'PRODUCT') RETURNING promotion_key
        )
        INSERT INTO promotion.product_promotion (
            promotion_key, product_promotion_product_key, product_promotion_discount_percentage
        )
        SELECT promotion_key, $1, 75 FROM promotion_row
        """,
        product_key,
    )
    data._execute(
        """
        WITH promotion_row AS (
            INSERT INTO promotion.promotion (
                promotion_id, promotion_type, promotion_quantity, promotion_start_date, promotion_end_date
            )
            VALUES ('KM-0002', 'CODE', 10, now() - interval '1 day', now() + interval '1 day')
            RETURNING promotion_key
        )
        INSERT INTO promotion.code_promotion (
            promotion_key, code_promotion_code, code_promotion_discount_percentage, code_promotion_thresh_price
        )
        SELECT promotion_key, 'STATS10', 10, 0 FROM promotion_row
        """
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
    assert sum(row.total for row in stats.top_products) == data._value(
        'SELECT order_total_price - order_shipping_fee FROM ordering."order" WHERE order_key = $1',
        order_key,
    )


def test_uc37_ac13_annual_chart_places_losses_below_zero(reporting_db, monkeypatch):
    from app.modules.reporting import router as routes

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return DELIVERED_AT.astimezone(tz)

    monkeypatch.setattr(routes, "datetime", FixedClock)
    client, data = reporting_db
    data.sign_in(client, "employee")
    variant, _ = data.product("Sản phẩm thử")
    for year, revenue in ((2024, 80_000), (2025, 100_000), (2026, 120_000)):
        delivered = DELIVERED_AT.replace(year=year)
        data.order("DELIVERED", delivered, delivered_at=delivered,
                   lines=[(variant, 1, 100_000)], subtotal=revenue)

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
