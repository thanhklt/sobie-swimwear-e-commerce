"""Kiểm tra tiêu chí UC-28..31, UC-36 và UC-40 ở tầng nghiệp vụ."""

import asyncio
from contextlib import asynccontextmanager, nullcontext
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.database.dependencies import get_session_factory
from app.modules.catalog.services import lookups as catalog_service
from app.modules.promotion import errors as promotion_errors
from app.modules.promotion.repository import campaigns as campaign_repository
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services import _common as promotion_common
from app.modules.promotion.services import campaigns, discounts, listing, management
from app.modules.shopping.repository import carts as cart_repository
from app.modules.shopping.services import carts as shopping_service
from app.shared.money import discounted_price, percent_of


def test_uc28_ac10_round_half_up_product_price():
    assert discounted_price(199_999, Decimal("15")) == 169_999


def test_uc28_ac4_product_promotion_is_immediately_active():
    row = {"promotion_status": "ENABLED", "promotion_start_date": None,
           "promotion_end_date": None, "promotion_used_amount": 0,
           "promotion_quantity": None}
    assert listing.display_status(row) == "Đang hiệu lực"


def test_uc28_ac1_product_price_uses_active_product_promotion(monkeypatch):
    async def product_key(_db, product_id):
        assert product_id == "SP-0001"
        return "product-key"
    async def promotion(_db, product_id):
        assert product_id == "product-key"
        return {"discount_percentage": Decimal("10"), "promotion_id": "KM-0001"}
    monkeypatch.setattr(catalog_service, "active_product_key", product_key)
    monkeypatch.setattr(promotion_repository, "read_a_promotion_for_product", promotion)
    assert asyncio.run(discounts.product_price(object(), "SP-0001", 300_000)) == (270_000, "KM-0001")


@pytest.mark.parametrize("form", [
    {"promotion_type": "PRODUCT", "discount_percentage": 0, "product_id": "SP-0001"},
    {"promotion_type": "PRODUCT", "discount_percentage": 120, "product_id": "SP-0001"},
    {"promotion_type": "PRODUCT", "discount_percentage": 10, "product_id": ""},
])
def test_uc28_ac5_invalid_product_promotion_is_rejected_before_save(form):
    with pytest.raises(ValueError):
        asyncio.run(management.create_promotion(lambda: nullcontext(object()), form))


def test_uc29_ac4_invalid_schedule_is_rejected_before_save():
    campaign_form = {
        "campaign_name": "Chiến dịch lỗi lịch",
        "budget_amount": 0,
        "start_date": datetime(2026, 11, 25).date(),
        "end_date": datetime(2026, 11, 20).date(),
    }
    with pytest.raises(ValueError):
        asyncio.run(campaigns.create_campaign(lambda: nullcontext(object()), campaign_form))
    promo_form = {
        "campaign_id": "",
        "promotion_type": "ORDER",
        "discount_percentage": 10,
        "threshold_price": -1,
        "quantity": 0,
    }
    with pytest.raises(ValueError):
        asyncio.run(management.create_promotion(lambda: nullcontext(object()), promo_form))


def test_uc29_ac10_status_uses_enabled_and_time_window():
    now = datetime(2026, 11, 20, 12, tzinfo=UTC)
    upcoming = {"promotion_status": "ENABLED", "promotion_start_date": now + timedelta(days=5),
                "promotion_end_date": now + timedelta(days=10), "promotion_used_amount": 0,
                "promotion_quantity": 10}
    stopped = {**upcoming, "promotion_status": "DISABLED"}
    assert listing.display_status(upcoming, now) == "Sắp diễn ra"
    assert listing.display_status(stopped, now) == "Đã kết thúc"


def test_uc29_uc30_ac11_end_of_selected_day_asia_ho_chi_minh():
    """End date 20/11 ICT applies until exclusive 00:00 21/11 ICT."""
    from zoneinfo import ZoneInfo
    from datetime import date

    local = ZoneInfo("Asia/Ho_Chi_Minh")
    end_bound = promotion_common._as_utc(date(2026, 11, 20), next_day=True)
    assert end_bound == datetime(2026, 11, 20, 17, 0, tzinfo=UTC)  # 00:00 21/11 ICT

    just_before = datetime(2026, 11, 20, 16, 59, 59, tzinfo=UTC)  # 23:59:59 20/11 ICT
    at_boundary = end_bound
    row = {
        "promotion_status": "ENABLED",
        "promotion_start_date": promotion_common._as_utc(date(2026, 11, 1)),
        "promotion_end_date": end_bound,
        "promotion_used_amount": 0,
        "promotion_quantity": 10,
    }
    assert listing.display_status(row, just_before) == "Đang hiệu lực"
    assert listing.display_status(row, at_boundary) == "Đã kết thúc"
    assert just_before.astimezone(local).date().isoformat() == "2026-11-20"
    assert at_boundary.astimezone(local).date().isoformat() == "2026-11-21"


@pytest.fixture
def product_promotion_cart(monkeypatch):
    account_key, variant_key, product_key, promotion_key = (uuid4() for _ in range(4))
    variant = SimpleNamespace(
        variant_product_key=product_key,
        product_name="Sản phẩm A",
        size_name="M",
        variant_sell_price=300_000,
        sellable=True,
    )

    async def cart_quantities(_db, key):
        assert key == account_key
        return {variant_key: 2}

    async def cart_variants(_db, keys):
        assert set(keys) == {variant_key}
        return {variant_key: variant}

    async def stock(_db, keys):
        assert set(keys) == {variant_key}
        return {variant_key: 2}

    async def product_promotions(_db, keys):
        assert set(keys) == {product_key}
        return {product_key: {
            "promotion_key": promotion_key,
            "promotion_id": "KM-0001",
            "discount_percentage": Decimal("10"),
        }}

    monkeypatch.setattr(cart_repository, "read_cart_item_quantities", cart_quantities)
    monkeypatch.setattr(shopping_service, "get_cart_variants", cart_variants)
    monkeypatch.setattr(shopping_service.catalog, "get_stock", stock)
    monkeypatch.setattr(promotion_repository, "read_promotions_for_products", product_promotions)
    return account_key, promotion_key


# UC-31 AC-1: Khuyến mãi theo sản phẩm được tính vào tạm tính
def test_uc31_ac1_product_promotion_in_line_price(product_promotion_cart):
    account_key, promotion_key = product_promotion_cart

    line, = asyncio.run(shopping_service.get_checkout_items(object(), account_key))

    assert line["original_unit_price"] == 300_000
    assert line["unit_price"] == 270_000
    assert line["line_total"] == 540_000
    assert str(line["product_promotion_key"]) == str(promotion_key)


# UC-31 AC-5: Khuyến mãi theo sản phẩm cộng với mức giảm được chọn
def test_uc31_ac5_product_promotion_with_order_discount(monkeypatch, product_promotion_cart):
    from app.modules.ordering.services import checkout

    account_key, _ = product_promotion_cart

    @asynccontextmanager
    async def session_factory():
        yield object()

    async def profile(_db, key):
        assert key == account_key
        return None

    async def eligible(_db, subtotal, _now):
        assert subtotal == 540_000
        return [{
            "promotion_key": "order-key",
            "promotion_id": "KM-0002",
            "discount_percentage": Decimal("5"),
        }]

    monkeypatch.setattr(checkout.identity_service, "account_checkout_profile", profile)
    monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", eligible)

    quote = asyncio.run(checkout.build_checkout_quote(session_factory, account_key))

    assert quote["subtotal"] == 540_000
    assert quote["selected_source"] == "ORDER"
    assert quote["discount_amount"] == 27_000


def test_uc31_ac2_ac3_ac4_select_larger_discount_and_prefer_voucher_on_tie(monkeypatch):
    async def quote(order_percent, voucher_percent):
        async def eligible(db, subtotal, now):
            return [] if order_percent is None else [{
                "promotion_key": "order-key", "promotion_id": "KM-0001",
                "discount_percentage": Decimal(order_percent),
            }]

        async def voucher(db, code):
            if voucher_percent is None:
                return None
            now = datetime.now(UTC)
            return {"promotion_key": "code-key", "promotion_id": "KM-0002",
                    "promotion_status": "ENABLED", "promotion_used_amount": 0,
                    "promotion_quantity": 10, "promotion_start_date": now - timedelta(days=1),
                    "promotion_end_date": now + timedelta(days=1),
                    "threshold_price": 0, "discount_percentage": Decimal(voucher_percent)}

        monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", eligible)
        monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", voucher)
        return await discounts.quote_order_discount(object(), 500_000, voucher_code="SUMMER10")

    assert asyncio.run(quote("6", "10"))["selected_source"] == "CODE"
    assert asyncio.run(quote("10", "6"))["selected_source"] == "ORDER"
    assert asyncio.run(quote("8", "8"))["selected_source"] == "CODE"


def test_uc31_ac10_reconfirm_when_only_source_changes():
    previous = {"selected_discount": 40_000, "selected_source": "CODE", "selected_promotion_id": "KM-0002"}
    current = {"selected_discount": 40_000, "selected_source": "ORDER", "selected_promotion_id": "KM-0001"}
    assert discounts.quote_requires_reconfirm(previous, current) is True
    same = {"selected_discount": 40_000, "selected_source": "CODE", "selected_promotion_id": "KM-0002"}
    assert discounts.quote_requires_reconfirm(previous, same) is False


# UC-31 AC-10: Hết lượt ngay lúc xác nhận
def test_uc31_ac10_out_of_uses_at_confirm_does_not_create_order(monkeypatch):
    from app.modules.ordering import errors
    from app.modules.ordering.services import checkout

    transaction = AsyncMock()
    db = SimpleNamespace(begin=lambda: transaction)

    @asynccontextmanager
    async def session_factory():
        yield db

    variant = SimpleNamespace(
        sellable=True, variant_product_key="product-key", variant_sell_price=400_000,
    )
    monkeypatch.setattr(checkout, "get_cart_variants", AsyncMock(return_value={"variant-key": variant}))
    monkeypatch.setattr(
        shopping_service, "list_cart_variant_quantities", AsyncMock(return_value={"variant-key": 1}),
    )
    catalog = checkout.catalog_facade
    monkeypatch.setattr(catalog, "lock_stock", AsyncMock(return_value={"variant-key": {"quantity": 1}}))
    monkeypatch.setattr(catalog, "get_cost_price", AsyncMock(return_value=200_000))
    deduct_stock = AsyncMock()
    monkeypatch.setattr(catalog, "deduct_stock", deduct_stock)

    orders = checkout.order_repository
    monkeypatch.setattr(orders, "read_a_payment_key_by_name", AsyncMock(return_value="cod-key"))
    monkeypatch.setattr(orders, "read_a_order_code_exists", AsyncMock(return_value=False))
    create_order = AsyncMock()
    monkeypatch.setattr(orders, "create_a_order", create_order)

    now = datetime.now(UTC)
    voucher = {
        "promotion_key": "voucher-key", "promotion_id": "KM-0001", "code": "SUMMER10",
        "promotion_status": "ENABLED", "promotion_used_amount": 9, "promotion_quantity": 10,
        "promotion_start_date": now - timedelta(days=1), "promotion_end_date": now + timedelta(days=1),
        "threshold_price": 0, "discount_percentage": Decimal("10"),
    }
    order_promotion = {
        "promotion_key": "order-promotion-key", "promotion_id": "KM-0002", "discount_percentage": Decimal("10"),
    }
    promotions = promotion_repository
    monkeypatch.setattr(promotions, "read_promotions_for_products", AsyncMock(return_value={}))
    monkeypatch.setattr(promotions, "read_promotions_eligible_for_order", AsyncMock(return_value=[order_promotion]))
    monkeypatch.setattr(promotions, "read_a_promotion_by_code", AsyncMock(return_value=voucher))
    increment_used = AsyncMock(return_value=False)
    monkeypatch.setattr(promotions, "update_a_promotion_used_amount_increment", increment_used)

    monkeypatch.setattr(shopping_service, "get_checkout_items", AsyncMock(return_value=[{
        "variant_key": "variant-key", "quantity": 1, "original_unit_price": 400_000, "line_total": 400_000,
        "product_promotion_key": None, "sellable": True, "in_stock": True, "available": 1,
    }]))
    monkeypatch.setattr(checkout.identity_service, "account_checkout_profile", AsyncMock(return_value=None))
    quote = asyncio.run(checkout.build_checkout_quote(session_factory, "customer-key", voucher_code="SUMMER10"))
    assert (quote["subtotal"], quote["discount_amount"], quote["selected_source"]) == (400_000, 40_000, "CODE")

    with pytest.raises(errors.DiscountChangedError, match="Khuyến mãi vừa hết lượt"):
        asyncio.run(checkout.place_cod_order(
            session_factory,
            account_key="customer-key",
            shipping={"name": "Khách", "phone": "0900000000", "house_number": "1 A", "ward": "B", "city": "C"},
            voucher_code="SUMMER10",
            previous_quote={
                "subtotal": quote["subtotal"], "selected_discount": quote["discount_amount"],
                "selected_source": quote["selected_source"], "quote_token": quote["quote_token"],
            },
        ))

    increment_used.assert_awaited_once_with(db, "voucher-key")
    deduct_stock.assert_not_awaited()
    create_order.assert_not_awaited()
    transaction.__aexit__.assert_awaited_once()
    assert transaction.__aexit__.await_args.args[0] is errors.DiscountChangedError


def test_uc31_invalid_voucher_still_keeps_best_order_promotion(monkeypatch):
    async def eligible(_db, _subtotal, _now):
        return [{"promotion_key": "order-key", "promotion_id": "KM-0003",
                 "discount_percentage": Decimal("10")}]

    async def no_voucher(_db, _code):
        return None

    monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", eligible)
    monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", no_voucher)
    quote = asyncio.run(discounts.quote_order_discount(
        object(), 500_000, voucher_code="KM-0001",
    ))
    assert quote["selected_source"] == "ORDER"
    assert quote["selected_promotion_id"] == "KM-0003"
    assert quote["selected_discount"] == 50_000
    assert quote["notice"] == "Voucher không hợp lệ."


def test_uc31_ac11_refund_applies_to_order_and_voucher(monkeypatch):
    calls = []

    async def decrement(_db, key):
        calls.append(key)

    monkeypatch.setattr(promotion_repository, "update_a_promotion_used_amount_decrement", decrement)
    asyncio.run(discounts.refund_promotion(object(), "order-promo-key"))
    asyncio.run(discounts.refund_promotion(object(), "voucher-promo-key"))
    assert calls == ["order-promo-key", "voucher-promo-key"]


def test_promotion_sql_uses_existing_schema_when_database_is_configured():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        pytest.skip("Set DATABASE_URL to run the PostgreSQL integration check.")

    async def check():
        from sqlmodel import select
        from app.modules.promotion.repository import campaigns as camp_repo
        from app.modules.promotion.repository import promotions as repository
        from app.modules.catalog import models as catalog_models
        from app.database.engine import engine, session_factory

        class RollbackCheck(Exception):
            pass

        async with session_factory() as db:
            try:
                async with db.begin():
                    now = datetime.now(UTC)
                    active_prod_key = (
                        await db.exec(
                            select(catalog_models.Product.product_key)
                            .where(catalog_models.Product.product_status == "ACTIVE")
                            .limit(1)
                        )
                    ).first()
                    assert active_prod_key is not None
                    campaign = await camp_repo.create_a_campaign(db, {
                        "campaign_name": "Chiến dịch smoke test",
                        "campaign_description": "Kiểm thử tích hợp",
                        "budget_amount": 10_000_000,
                        "start_date": now - timedelta(days=1),
                        "end_date": now + timedelta(days=2),
                    })
                    ckey = campaign["campaign_key"]
                    product = await repository.create_a_promotion(db, {
                        "campaign_key": ckey,
                        "promotion_type": "PRODUCT", "discount_percentage": Decimal("10"),
                        "product_key": active_prod_key, "quantity": None,
                    })
                    order = await repository.create_a_promotion(db, {
                        "campaign_key": ckey,
                        "promotion_type": "ORDER", "discount_percentage": Decimal("8"),
                        "threshold_price": 0, "quantity": 3,
                    })
                    voucher = await repository.create_a_promotion(db, {
                        "campaign_key": ckey,
                        "promotion_type": "CODE", "discount_percentage": Decimal("9"),
                        "threshold_price": 0, "quantity": 3,
                        "code": "UC30-SMOKE",
                    })
                    rows = await repository.read_promotions(db)
                    assert {row["promotion_type"] for row in rows} >= {"PRODUCT", "ORDER", "CODE"}
                    assert await repository.read_a_product_promotion_conflict(
                        db, product["product_key"], now - timedelta(days=1), now + timedelta(days=2),
                    ) is not None
                    assert await repository.read_a_promotion_by_code(db, "uc30-smoke") is not None
                    eligible = await repository.read_promotions_eligible_for_order(db, 100_000, now)
                    assert any(row["promotion_key"] == order["promotion_key"] for row in eligible)
                    quote = await discounts.quote_order_discount(
                        db, 100_000, voucher_code="KM-0001", now=now,
                    )
                    assert quote["selected_source"] == "ORDER"
                    assert quote["selected_discount"] > 0
                    assert quote["notice"] == "Voucher không hợp lệ."
                    assert product["promotion_id"].startswith("KM-")
                    assert voucher["promotion_id"].startswith("KM-")
                    raise RollbackCheck
            except RollbackCheck:
                pass
        await engine.dispose()

    asyncio.run(check())

def test_uc28_29_30_ac2_admin_template_has_confirmation_and_no_edit(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.promotion.routers import _portal as promotion_router
    from app.modules.catalog.services import lookups as catalog_service

    async def rows(_db, *_args):
        return []
    async def products(_db):
        return []
    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(listing, "list_promotions", rows)
    monkeypatch.setattr(catalog_service, "active_products_for_promotion", products)
    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        response = TestClient(app).get("/portal/promotion/promotions")
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "Xác nhận tạo" in response.text
    assert "đã tạo thì không thể sửa" in response.text
    assert "Số lượt tối đa" in response.text
    assert "Sửa chương trình" not in response.text
    assert '<link rel="stylesheet" href="/static/css/promotion-admin.css">' in response.text
    stylesheet = Path(__file__).resolve().parents[2] / "app/static/css/promotion-admin.css"
    assert "label[hidden],[hidden]{display:none!important}" in stylesheet.read_text(encoding="utf-8")
    assert "control.disabled=!show" in response.text


@pytest.mark.parametrize("query", [
    "?kind=PRODUCT&date_from=&date_to=",
    "?date_from=2026-11-01&date_to=",
    "?date_from=&date_to=2026-11-30",
    "?date_from=not-a-date&date_to=",
])
def test_promotion_list_optional_date_filters_do_not_return_422(query, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.promotion.routers import _portal as promotion_router
    from app.modules.catalog.services import lookups as catalog_service

    async def rows(_db, *_args):
        return []
    async def products(_db):
        return []
    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(listing, "list_promotions", rows)
    monkeypatch.setattr(catalog_service, "active_products_for_promotion", products)
    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        response = TestClient(app).get("/portal/promotion/promotions" + query)
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    if "not-a-date" in query:
        assert "Ngày lọc không hợp lệ." in response.text


def test_promotion_list_renders_threshold_price_with_vnd_filter(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.promotion.routers import _portal as promotion_router
    from app.modules.catalog.services import lookups as catalog_service

    async def rows(_db, *_args):
        return [{
            "promotion_id": "KM-0001",
            "promotion_type": "CODE",
            "code": "HE2026",
            "product_id": None,
            "discount_percentage": Decimal("15"),
            "threshold_price": 300000,
            "used_amount": 0,
            "quantity": 100,
            "start_date": datetime(2026, 6, 1, tzinfo=UTC),
            "end_date": datetime(2026, 6, 30, tzinfo=UTC),
            "status": "Đang hiệu lực",
        }]

    async def products(_db):
        return []

    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(listing, "list_promotions", rows)
    monkeypatch.setattr(catalog_service, "active_products_for_promotion", products)
    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        response = TestClient(app).get("/portal/promotion/promotions")
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)
    assert response.status_code == 200
    assert "HE2026" in response.text
    assert "300.000₫" in response.text


# UC-28 AC-6: Sản phẩm đã thuộc khuyến mãi khác có thời gian chiến dịch chồng lấn thì báo lỗi, không lưu
def test_uc28_ac6_product_already_in_active_promotion_is_rejected(monkeypatch):
    @asynccontextmanager
    async def fake_tx(_db):
        yield

    now = datetime.now(UTC)
    open_campaign = {
        "campaign_key": uuid4(),
        "campaign_id": "CD-0001",
        "campaign_name": "Chiến dịch Hè",
        "campaign_status": "ENABLED",
        "campaign_budget_amount": 10_000_000,
        "campaign_used_amount": 0,
        "campaign_start_date": now - timedelta(days=1),
        "campaign_end_date": now + timedelta(days=5),
    }
    monkeypatch.setattr(management, "transaction", fake_tx)
    monkeypatch.setattr(promotion_repository, "create_a_promotion_lock", AsyncMock())
    monkeypatch.setattr(campaign_repository, "read_a_campaign_by_id", AsyncMock(return_value=open_campaign))
    monkeypatch.setattr(catalog_service, "active_product_key", AsyncMock(return_value="prod-key"))
    monkeypatch.setattr(
        promotion_repository,
        "read_a_product_promotion_conflict",
        AsyncMock(return_value={"promotion_id": "KM-0001", "campaign_id": "CD-0001"}),
    )
    create_repo = AsyncMock()
    monkeypatch.setattr(promotion_repository, "create_a_promotion", create_repo)

    with pytest.raises(promotion_errors.PromotionValidationError) as exc_info:
        asyncio.run(
            management.create_promotion(
                lambda: nullcontext(object()),
                {"campaign_id": "CD-0001", "promotion_type": "PRODUCT", "discount_percentage": "10", "product_id": "SP-0001"},
            )
        )
    assert exc_info.value.field == "product_id"
    assert "SP-0001" in str(exc_info.value)
    create_repo.assert_not_awaited()


# UC-29 AC-4 / UC-30 AC-5: Dữ liệu không hợp lệ báo lỗi tại từng trường tương ứng, không lưu
def test_uc29_ac4_uc30_ac5_validate_returns_all_field_errors():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.promotion.routers import _portal as promotion_router

    def fake_db():
        return lambda: nullcontext(object())

    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/portal/promotion/promotions/validate",
            headers={"Origin": "http://testserver"},
            data={
                "campaign_id": "",
                "promotion_type": "CODE",
                "discount_percentage": "0",
                "threshold_price": "-100",
                "quantity": "0",
                "code": "   ",
            },
        )
        camp_response = client.post(
            "/api/v1/portal/promotion/campaigns/validate",
            headers={"Origin": "http://testserver"},
            data={
                "campaign_name": "   ",
                "budget_amount": "0",
                "start_date": "2026-11-25",
                "end_date": "2026-11-20",
            },
        )
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)

    assert response.status_code == 422
    errors = response.json()["errors"]
    assert set(errors) == {"campaign_id", "discount_percentage", "threshold_price", "quantity", "code"}

    assert camp_response.status_code == 422
    assert set(camp_response.json()["errors"]) == {"campaign_name", "budget_amount", "end_date"}


# UC-29 AC-9 / UC-30 AC-9: Lọc danh sách theo khoảng thời gian giao nhau (kể cả giao một phần)
def test_uc29_ac9_uc30_ac9_date_range_intersection_filter(monkeypatch):
    from datetime import date
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.promotion.routers import _portal as promotion_router

    def _row(pid: str, code: str, s_day: int, s_month: int, e_day: int, e_month: int):
        return {
            "promotion_id": pid,
            "promotion_type": "CODE",
            "code": code,
            "product_id": None,
            "discount_percentage": Decimal("10"),
            "threshold_price": 100_000,
            "used_amount": 0,
            "quantity": 10,
            "is_exhausted": False,
            "start_date": datetime(2026, s_month, s_day, tzinfo=promotion_common._LOCAL_TZ),
            "end_date": datetime(2026, e_month, e_day, tzinfo=promotion_common._LOCAL_TZ),
            "status": "Đang hiệu lực",
        }

    sample_rows = [
        _row("KM-0001", "A1", 1, 11, 10, 11),
        _row("KM-0002", "B2", 20, 11, 30, 11),
        _row("KM-0003", "C3", 5, 12, 31, 12),
    ]
    filtered = listing.filter_promotions_by_date(sample_rows, date(2026, 11, 5), date(2026, 11, 25))
    assert [r["code"] for r in filtered] == ["A1", "B2"]

    async def rows(_db, *_args):
        return sample_rows

    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(listing, "list_promotions", rows)
    monkeypatch.setattr(listing, "list_selectable_products", AsyncMock(return_value=[]))
    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        res = TestClient(app).get("/portal/promotion/promotions?kind=CODE&date_from=2026-11-05&date_to=2026-11-25")
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)

    assert res.status_code == 200
    assert "A1" in res.text and "B2" in res.text
    assert "C3" not in res.text


# UC-30 AC-1 & AC-4 [GD]: Lưu voucher đúng hoa/thường và chặn trùng mã không phân biệt hoa thường
def test_uc30_ac1_ac4_voucher_code_keeps_case_and_rejects_case_insensitive_duplicate(monkeypatch):
    @asynccontextmanager
    async def fake_tx(_db):
        yield

    db = object()
    now = datetime.now(UTC)
    open_campaign = {
        "campaign_key": uuid4(),
        "campaign_id": "CD-0001",
        "campaign_name": "Chiến dịch Hè",
        "campaign_status": "ENABLED",
        "campaign_budget_amount": 10_000_000,
        "campaign_used_amount": 0,
        "campaign_start_date": now - timedelta(days=1),
        "campaign_end_date": now + timedelta(days=5),
    }
    monkeypatch.setattr(management, "transaction", fake_tx)
    monkeypatch.setattr(promotion_repository, "create_a_promotion_lock", AsyncMock())
    monkeypatch.setattr(campaign_repository, "read_a_campaign_by_id", AsyncMock(return_value=open_campaign))
    code_exists = AsyncMock(return_value=False)
    monkeypatch.setattr(promotion_repository, "read_a_code_promotion_exists", code_exists)
    create_repo = AsyncMock(side_effect=lambda _db, data: {
        "promotion_id": "KM-0005", "promotion_used_amount": 0, **data,
    })
    monkeypatch.setattr(promotion_repository, "create_a_promotion", create_repo)

    form = {
        "campaign_id": "CD-0001",
        "promotion_type": "CODE",
        "discount_percentage": "10",
        "threshold_price": "300000",
        "quantity": "100",
        "code": "Summer10",
    }
    saved = asyncio.run(management.create_promotion(lambda: nullcontext(db), form))
    assert saved["code"] == "Summer10"
    assert saved["promotion_used_amount"] == 0
    code_exists.assert_awaited_once_with(db, "Summer10")

    code_exists.side_effect = lambda _db, code: code.lower() == saved["code"].lower()
    duplicate = {**form, "code": "SUMMER10"}
    with pytest.raises(promotion_errors.PromotionValidationError, match="Mã voucher đã tồn tại") as exc_info:
        asyncio.run(management.validate_promotion(lambda: nullcontext(db), duplicate))
    assert exc_info.value.field == "code"
    code_exists.assert_awaited_with(db, "SUMMER10")

    with pytest.raises(promotion_errors.PromotionValidationError, match="Mã voucher đã tồn tại") as exc_info:
        asyncio.run(management.create_promotion(lambda: nullcontext(db), duplicate))
    assert exc_info.value.field == "code"
    create_repo.assert_awaited_once()


# UC-31 3a: Không nhập voucher (hoặc chỉ nhập khoảng trắng) và không có khuyến mãi hóa đơn -> mức giảm = 0
def test_uc31_3a_whitespace_voucher_treated_as_empty(monkeypatch):
    monkeypatch.setattr(promotion_repository, "read_promotions_eligible_for_order", AsyncMock(return_value=[]))
    find_code = AsyncMock()
    monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", find_code)

    quote = asyncio.run(discounts.quote_order_discount(object(), 200_000, voucher_code="   "))
    assert quote["selected_discount"] == 0
    assert quote["voucher_error"] is False
    assert quote["notice"] is None
    find_code.assert_not_awaited()


# UC-31 AC-3, AC-6, AC-7, AC-8: Báo lỗi voucher theo từng tình huống và chọn khuyến mãi hóa đơn khi lợi hơn
def test_uc31_ac3_ac6_ac7_ac8_voucher_notices_and_order_beats_voucher(monkeypatch):
    now = datetime(2026, 11, 20, 12, tzinfo=UTC)
    monkeypatch.setattr(
        promotion_repository,
        "read_promotions_eligible_for_order",
        AsyncMock(return_value=[{"promotion_key": "ok", "promotion_id": "KM-0009", "discount_percentage": Decimal("20")}]),
    )

    cases = [
        ({"promotion_status": "DISABLED"}, "Voucher không hợp lệ.", True),
        (
            {
                "promotion_status": "ENABLED",
                "promotion_start_date": now + timedelta(days=1),
                "promotion_end_date": now + timedelta(days=5),
                "promotion_used_amount": 0,
                "promotion_quantity": 5,
                "threshold_price": 0,
                "discount_percentage": Decimal("10"),
            },
            "Voucher chưa đến thời gian hiệu lực.",
            True,
        ),
        (
            {
                "promotion_status": "ENABLED",
                "promotion_start_date": now - timedelta(days=5),
                "promotion_end_date": now,
                "promotion_used_amount": 0,
                "promotion_quantity": 5,
                "threshold_price": 0,
                "discount_percentage": Decimal("10"),
            },
            "Voucher đã hết hạn.",
            True,
        ),
        (
            {
                "promotion_status": "ENABLED",
                "promotion_start_date": now - timedelta(days=5),
                "promotion_end_date": now + timedelta(days=5),
                "promotion_used_amount": 5,
                "promotion_quantity": 5,
                "threshold_price": 0,
                "discount_percentage": Decimal("10"),
            },
            "Voucher đã hết lượt sử dụng.",
            True,
        ),
        (
            {
                "promotion_status": "ENABLED",
                "promotion_start_date": now - timedelta(days=5),
                "promotion_end_date": now + timedelta(days=5),
                "promotion_used_amount": 0,
                "promotion_quantity": 5,
                "threshold_price": 500_000,
                "discount_percentage": Decimal("10"),
            },
            "Đơn hàng cần đạt tối thiểu 500.000đ để dùng voucher.",
            True,
        ),
        (
            {
                "promotion_key": "vk",
                "promotion_id": "KM-0010",
                "code": "SMALL10",
                "promotion_status": "ENABLED",
                "promotion_start_date": now - timedelta(days=5),
                "promotion_end_date": now + timedelta(days=5),
                "promotion_used_amount": 0,
                "promotion_quantity": 5,
                "threshold_price": 100_000,
                "discount_percentage": Decimal("10"),
            },
            "Khuyến mãi theo hóa đơn giảm nhiều hơn; voucher không được áp dụng.",
            False,
        ),
    ]
    for voucher_row, expected_notice, expected_error in cases:
        monkeypatch.setattr(promotion_repository, "read_a_promotion_by_code", AsyncMock(return_value=voucher_row))
        quote = asyncio.run(discounts.quote_order_discount(object(), 300_000, voucher_code="TEST", now=now))
        assert quote["notice"] == expected_notice
        assert quote["voucher_error"] is expected_error
        assert quote["selected_source"] == "ORDER"


# UC-28 AC-1 / AC-10: Khuyến mãi theo sản phẩm hiển thị giá gốc và giá sau giảm làm tròn ROUND_HALF_UP
def test_uc28_ac10_product_promotion_shows_original_and_discounted_prices(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.catalog import facade as catalog_facade
    from app.modules.catalog.services import lookups as catalog_service
    from app.modules.promotion.routers import _portal as promotion_router

    prod_key = uuid4()

    @asynccontextmanager
    async def fake_tx(_db):
        yield

    async def repo_rows(_db, *_args):
        return [{
            "promotion_id": "KM-0003",
            "promotion_type": "PRODUCT",
            "promotion_status": "ENABLED",
            "promotion_quantity": None,
            "promotion_used_amount": 0,
            "promotion_start_date": None,
            "promotion_end_date": None,
            "promotion_home_order_no": None,
            "discount_percentage": Decimal("15"),
            "product_key": prod_key,
            "code": None,
            "threshold_price": None,
        }]

    def fake_db():
        return lambda: nullcontext(object())

    monkeypatch.setattr(listing, "transaction", fake_tx)
    monkeypatch.setattr(management, "transaction", fake_tx)
    monkeypatch.setattr(promotion_repository, "read_promotions", repo_rows)
    monkeypatch.setattr(
        catalog_facade,
        "get_products_by_keys",
        AsyncMock(return_value={prod_key: SimpleNamespace(product_id="SP-0002", product_name="Bikini Hoa Nhí")}),
    )
    monkeypatch.setattr(
        catalog_facade,
        "get_product_variant_prices",
        AsyncMock(return_value={prod_key: [{"size": "S", "price": 199_999}, {"size": "M", "price": 300_000}]}),
    )
    monkeypatch.setattr(
        catalog_service,
        "active_products_for_promotion",
        AsyncMock(return_value=[{
            "product_id": "SP-0002",
            "product_name": "Bikini Hoa Nhí",
            "min_price": 199_999,
            "max_price": 300_000,
            "size_prices": [{"size": "S", "price": 199_999}, {"size": "M", "price": 300_000}],
        }]),
    )
    now = datetime.now(UTC)
    open_campaign = {
        "campaign_key": uuid4(),
        "campaign_id": "CD-0001",
        "campaign_name": "Chiến dịch Hè",
        "campaign_status": "ENABLED",
        "campaign_budget_amount": 10_000_000,
        "campaign_used_amount": 0,
        "campaign_start_date": now - timedelta(days=1),
        "campaign_end_date": now + timedelta(days=5),
    }
    monkeypatch.setattr(campaign_repository, "read_a_campaign_by_id", AsyncMock(return_value=open_campaign))
    monkeypatch.setattr(catalog_service, "active_product_key", AsyncMock(return_value=prod_key))
    monkeypatch.setattr(promotion_repository, "read_a_product_promotion_conflict", AsyncMock(return_value=None))

    app.dependency_overrides[promotion_router._employee_only] = lambda: object()
    app.dependency_overrides[get_session_factory] = fake_db
    try:
        client = TestClient(app)
        res_page = client.get("/portal/promotion/promotions")
        res_val = client.post(
            "/api/v1/portal/promotion/promotions/validate",
            headers={"Origin": "http://testserver"},
            data={"campaign_id": "CD-0001", "promotion_type": "PRODUCT", "product_id": "SP-0002", "discount_percentage": "15"},
        )
    finally:
        app.dependency_overrides.pop(promotion_router._employee_only, None)
        app.dependency_overrides.pop(get_session_factory, None)

    assert res_page.status_code == 200
    assert "Giá gốc" in res_page.text
    assert "Giá sau giảm" in res_page.text
    assert "199.999₫" in res_page.text
    assert "169.999₫" in res_page.text
    assert "255.000₫" in res_page.text

    assert res_val.status_code == 200
    summary = res_val.json()["price_summary"]
    assert summary["has_prices"] is True
    assert summary["original_range"] == "199.999đ – 300.000đ"
    assert summary["discounted_range"] == "169.999đ – 255.000đ"
    assert summary["sizes"] == [
        {"size": "S", "original": "199.999đ", "discounted": "169.999đ"},
        {"size": "M", "original": "300.000đ", "discounted": "255.000đ"},
    ]
