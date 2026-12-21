"""Kiểm tra các tiêu chí sắp xếp và lọc của UC-10 và UC-11."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.modules.catalog.services import browse, stock as stock_service
from app.modules.catalog.repository import products, taxonomy, storefront
from app.modules.catalog.schemas import SearchQuery
from app.database.dependencies import get_session_factory


class CompileOnlySession:
    def __init__(self):
        self.statement = None

    async def exec(self, query):
        self.statement = query.compile(dialect=postgresql.dialect())
        return []


@pytest.mark.parametrize(("sort", "direction"), [("name_asc", "ASC"), ("name_desc", "DESC")])
def test_uc10_ac31_32_uc11_ac20_21_name_order_and_tiebreaker(sort, direction):
    session = CompileOnlySession()
    filters = {"sort": sort, "q": r"A%_\B", "size_key": uuid4()}
    asyncio.run(products.read_products(session, filters))
    statement = session.statement
    sql = str(statement)

    assert "LEFT OUTER JOIN LATERAL" in sql
    assert "prices.min_price IS NOT NULL" in sql
    assert "unaccent(catalog.product.product_name) ILIKE" in sql
    assert "unaccent(coalesce(catalog.product.product_description" in sql
    assert "catalog.variant.variant_size_key" in sql
    assert "ESCAPE" in sql
    assert r"%A\%\_\\B%" in statement.params.values()
    assert sql.endswith(
        f"ORDER BY lower(unaccent(catalog.product.product_name)) {direction}, catalog.product.product_id ASC"
    ), sql


def patch_listing(monkeypatch, category_key, rows=None):
    async def read_taxonomies(db, kind):
        return [{"key": category_key, "name": "Đồ bơi"}] if kind == "categories" else []

    async def read_collections_for_staff(db):
        return []

    async def read_taxonomies_for_navigation(db):
        return []

    async def read_products_for_storefront(db):
        if rows is not None:
            return rows
        created_at = datetime.now(UTC)
        return [
            SimpleNamespace(
                product_key=uuid4(), product_id=f"SP-{index:04}", product_name=f"Đồ bơi {index}",
                product_description=None, product_created_at=created_at, image=None,
                product_gender_key=uuid4(), gender_name="Nữ",
                variant_keys=(), variant_size_names=(), size_keys=(), sellable_size_keys=(),
                min_price=300_000 if index < 14 else 500_000, max_price=500_000,
            )
            for index in range(1, 15)
        ]

    async def read_products_taxonomies(db, kind, product_keys):
        if kind == "categories":
            return {key: [{"key": category_key, "name": "Đồ bơi"}] for key in product_keys}
        return {}

    monkeypatch.setattr(taxonomy, "read_taxonomies", read_taxonomies)
    monkeypatch.setattr(taxonomy, "read_collections_for_staff", read_collections_for_staff)
    monkeypatch.setattr(storefront, "read_taxonomies_for_navigation", read_taxonomies_for_navigation)
    monkeypatch.setattr(storefront, "read_products_for_storefront", read_products_for_storefront)
    monkeypatch.setattr(taxonomy, "read_products_taxonomies", read_products_taxonomies)


@asynccontextmanager
async def session():
    yield None


def test_uc10_ac29_uc11_ac18_empty_and_boundary_prices():
    query = SearchQuery(min_price="", max_price="")
    assert (query.min_price, query.max_price) == (None, None)

    boundaries = SearchQuery(min_price="0", max_price="999999999999")
    assert (boundaries.min_price, boundaries.max_price) == (0, 999_999_999_999)


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [("-1", ""), ("1.5", ""), ("abc", ""), ("1000000000000", ""), ("400000", "300000")],
)
def test_uc10_ac29_uc11_ac18_invalid_price_bounds(minimum, maximum):
    with pytest.raises(ValidationError):
        SearchQuery(min_price=minimum, max_price=maximum)


def test_uc10_ac28_uc11_ac17_19_filter_by_card_price_before_pagination(monkeypatch):
    from app.modules.promotion import facade as promotion

    async def no_promotions(db, product_keys):
        return {}

    monkeypatch.setattr(promotion, "product_promotions_for_products", no_promotions)
    asyncio.run(check_card_price_filter(monkeypatch))


async def check_card_price_filter(monkeypatch):
    category_key = uuid4()
    patch_listing(monkeypatch, category_key)
    inclusive = SearchQuery(category=["Đồ bơi"], min_price=300_000, max_price=300_000, gender="Không có")
    first = await browse.search_products(session, inclusive)
    second = await browse.search_products(session, inclusive.model_copy(update={"page": 2}))
    assert (first["total"], first["pages"], len(first["items"]), len(second["items"])) == (13, 2, 12, 1)
    assert first["price_filter"] == {"min": 300_000, "max": 500_000}
    assert second["items"][0].product_id == "SP-0013"
    assert second["filters"]["min_price"] == 300_000
    assert first["filters"]["category"] == ["Đồ bơi"]
    assert "gender" not in first["filters"]

    empty = await browse.search_products(session, SearchQuery(q="Đồ bơi", min_price=400_000, max_price=499_999))
    assert empty["total"] == 0 and empty["pages"] == 0 and empty["page"] == 1
    assert empty["filters"]["q"] == "Đồ bơi"
    unbounded = await browse.search_products(session, SearchQuery(q="Đồ bơi"))
    upper = await browse.search_products(session, SearchQuery(q="Đồ bơi", max_price=300_000))
    assert unbounded["total"] == 14 and upper["total"] == 13


def patch_discount_listing(monkeypatch, prices):
    rows = [
        SimpleNamespace(
            product_key=uuid4(), product_id=product_id, product_name=f"Đồ bơi {product_id}",
            product_description=None, product_created_at=datetime.now(UTC), image=None,
            product_gender_key=uuid4(), gender_name="Nữ",
            variant_keys=(uuid4(),), variant_prices=(price,), variant_size_names=("M",),
            size_keys=(), sellable_size_keys=(),
            min_price=price, max_price=price,
        )
        for product_id, price in prices.items()
    ]
    async def available(db, keys):
        return {key: 1 for key in keys}

    monkeypatch.setattr(stock_service, "get_stock", available)
    patch_listing(monkeypatch, uuid4(), rows)
    return rows


# UC-10 AC-4: Đổi tiêu chí sắp xếp sang Giá tăng dần căn cứ theo giá sau khuyến mãi
# UC-10 AC-6: Hiển thị giá thấp nhất theo size và giá khuyến mãi trên thẻ sản phẩm
# UC-11 AC-6: Đổi tiêu chí sắp xếp theo giá tăng dần và giảm dần có phân trang 12 sp/trang và khóa phụ product_id ASC
def test_uc10_ac4_ac6_uc11_ac6_price_sort_and_card_use_sale_price(monkeypatch):
    from app.modules.promotion import facade as promotion

    prices = {"SP-0001": 200_000, "SP-0002": 300_000}
    prices.update({f"SP-{index:04}": 250_000 for index in range(3, 16)})
    rows = patch_discount_listing(monkeypatch, prices)
    discounted = next(row.product_key for row in rows if row.product_id == "SP-0002")

    async def half_price(db, product_keys):
        return {discounted: {"discount_percentage": Decimal("50")}}

    monkeypatch.setattr(promotion, "product_promotions_for_products", half_price)
    asyncio.run(check_sale_price_order())


async def check_sale_price_order():
    ascending = await browse.search_products(session, SearchQuery(q="Đồ bơi", sort="price_asc"))
    assert [item.product_id for item in ascending["items"]] == [
        "SP-0002", "SP-0001", *(f"SP-{index:04}" for index in range(3, 13)),
    ]
    card = ascending["items"][0]
    assert (card.price, card.sale_price, card.discount_percent) == (300_000, 150_000, Decimal("50"))

    descending = await browse.search_products(session, SearchQuery(q="Đồ bơi", sort="price_desc", page=2))
    assert [item.product_id for item in descending["items"]] == ["SP-0015", "SP-0001", "SP-0002"]

    cheap = await browse.search_products(session, SearchQuery(q="Đồ bơi", max_price=150_000))
    assert [item.product_id for item in cheap["items"]] == ["SP-0002"]
    assert cheap["price_filter"] == {"min": 150_000, "max": 250_000}


@pytest.mark.parametrize("sort", [None, "price_asc"])
# UC-10 AC-35: Sản phẩm còn hàng đứng trước trong danh mục
# UC-11 AC-29: Sản phẩm còn hàng đứng trước khi tìm kiếm
def test_uc10_ac35_uc11_ac29_in_stock_first(monkeypatch, sort):
    from app.modules.promotion import facade as promotion

    rows = patch_discount_listing(monkeypatch, {"SP-0001": 300_000, "SP-0002": 100_000})
    in_stock, sold_out = rows
    in_stock.product_created_at = datetime(2026, 11, 1, tzinfo=UTC)
    sold_out.product_created_at = datetime(2026, 11, 10, tzinfo=UTC)
    for row in rows:
        row.variant_keys = (uuid4(),)
        row.variant_size_names = ("M",)

    async def stock(db, keys):
        return {in_stock.variant_keys[0]: 1, sold_out.variant_keys[0]: 0}

    async def no_promotions(db, keys):
        return {}

    monkeypatch.setattr(stock_service, "get_stock", stock)
    monkeypatch.setattr(promotion, "product_promotions_for_products", no_promotions)
    for filters in ({"category": ["Đồ bơi"]}, {"q": "Đồ bơi"}):
        page = asyncio.run(browse.search_products(session, SearchQuery(sort=sort, **filters)))
        assert [(row.product_id, row.out_of_stock) for row in page["items"]] == [
            ("SP-0001", False), ("SP-0002", True),
        ]


@pytest.mark.parametrize("page", ["0", "-3", "abc", "1.5", ""])
# UC-10 AC-19: Số trang yêu cầu nhỏ hơn 1 hoặc không phải số hợp lệ khi có dữ liệu
def test_uc10_ac19_invalid_page_displays_first_page(monkeypatch, page):
    from fastapi.testclient import TestClient

    from app.main import app

    from unittest.mock import AsyncMock

    from app.modules.promotion import facade as promotion

    monkeypatch.setattr(promotion, "product_promotions_for_products", AsyncMock(return_value={}))
    patch_listing(monkeypatch, uuid4())
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: session)
    with TestClient(app, base_url="https://testserver") as client:
        response = client.get("/products", params={"category": "Đồ bơi", "page": page})
    assert response.status_code == 200
    assert response.context["page"] == 1
    assert len(response.context["items"]) == 12
    assert response.context["items"][0].product_id == "SP-0001"


# UC-10 AC-36: Lọc sản phẩm theo danh mục duy nhất
def test_uc10_ac36_filters_single_category_products(pr25, catalog_product):
    tag = uuid4().hex
    first = f"Bikini {tag}"
    second = f"Đồ bơi {tag}"
    product_a = catalog_product(f"Bikini {tag}", first, "Nữ")
    product_b = catalog_product(f"Đồ bơi {tag}", second, "Nữ")
    for categories, expected in (([first], {product_a.id}), ([second], {product_b.id}),
                                 ([first, second], {product_a.id, product_b.id})):
        listing = asyncio.run(browse.search_products(pr25.sessions, SearchQuery(q=tag, category=categories)))
        assert listing["total"] == len(expected)
        assert {item.product_id for item in listing["items"]} == expected
    listing = asyncio.run(browse.search_products(pr25.sessions, SearchQuery(q=tag)))
    assert {item.product_id for item in listing["items"]} == {product_a.id, product_b.id}

# UC-09, UC-10, UC-11, UC-12 AC-BUDGET — thẻ dùng chung
@pytest.mark.parametrize(("stock", "budget", "sale", "by_size", "sold_out"), [
    ((1, 1), 10_000, 10_000, False, False),
    ((1, 1), 9_999, None, False, False),
    ((0, 1), 10_000, None, False, False),
    ((0, 1), 20_000, None, True, False),
    ((0, 0), 20_000, None, False, True),
])
def test_uc10_ac_budget_card(monkeypatch, stock, budget, sale, by_size, sold_out):
    from app.modules.catalog.services import _common
    from app.modules.promotion import facade as promotion

    row, = patch_discount_listing(monkeypatch, {"SP-0001": 20_000})
    row.variant_keys = (uuid4(), uuid4())
    row.variant_prices = (20_000, 40_000)
    row.variant_size_names = ("S", "L")
    row.max_price = 40_000

    async def quantities(db, keys):
        return dict(zip(row.variant_keys, stock, strict=True))

    async def discounts(db, keys):
        return {row.product_key: {"discount_percentage": Decimal(50), "campaign_remaining_budget": budget}}

    monkeypatch.setattr(stock_service, "get_stock", quantities)
    monkeypatch.setattr(promotion, "product_promotions_for_products", discounts)
    percent, available, partial = asyncio.run(_common._product_availability(None, [row]))[row.product_key]
    card = _common._home_card(row.product_id, row.product_name, None, row.min_price, row.max_price,
                              percent, not available, (), partial)
    assert (card.price, card.sale_price, card.sale_by_size, card.out_of_stock) == (20_000, sale, by_size, sold_out)
    assert card.discount_percent == (Decimal(50) if sale else None)
