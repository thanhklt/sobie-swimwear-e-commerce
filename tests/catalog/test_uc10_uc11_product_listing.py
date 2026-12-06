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

from app.modules.catalog import service
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import SearchQuery
from app.modules.catalog.service import CatalogService


class CompileOnlySession:
    def __init__(self):
        self.statement = None

    async def exec(self, query):
        self.statement = query.compile(dialect=postgresql.dialect())
        return []


@pytest.mark.parametrize(("sort", "direction"), [("name_asc", "ASC"), ("name_desc", "DESC")])
def test_uc10_ac31_32_uc11_ac20_21_name_order_and_tiebreaker(sort, direction):
    repository = CatalogRepository()
    session = CompileOnlySession()
    filters = {"sort": sort, "q": r"A%_\B", "size_key": uuid4()}
    asyncio.run(repository.search_products(session, filters))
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


class FixtureRepository(CatalogRepository):
    def __init__(self, category_key):
        self.category_key = category_key

    async def list_taxonomy(self, db, kind):
        return [{"key": self.category_key, "name": "Đồ bơi"}] if kind == "categories" else []

    async def list_staff_collections(self, db):
        return []

    async def list_navigation_groups(self, db):
        return []

    async def storefront_product_rows(self, db):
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

    async def product_taxa(self, db, kind, product_keys):
        if kind == "categories":
            return {key: [{"key": self.category_key, "name": "Đồ bơi"}] for key in product_keys}
        return {}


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
    asyncio.run(check_card_price_filter())


async def check_card_price_filter():
    category_key = uuid4()
    repository = FixtureRepository(category_key)
    catalog = CatalogService(session, repository)
    inclusive = SearchQuery(category=["Đồ bơi"], min_price=300_000, max_price=300_000, gender="Không có")
    first = await catalog.search_products(inclusive)
    second = await catalog.search_products(inclusive.model_copy(update={"page": 2}))
    assert (first["total"], first["pages"], len(first["items"]), len(second["items"])) == (13, 2, 12, 1)
    assert first["price_filter"] == {"min": 300_000, "max": 500_000}
    assert second["items"][0].product_id == "SP-0013"
    assert second["filters"]["min_price"] == 300_000
    assert first["filters"]["category"] == ["Đồ bơi"]
    assert "gender" not in first["filters"]

    empty = await catalog.search_products(SearchQuery(q="Đồ bơi", min_price=400_000, max_price=499_999))
    assert empty["total"] == 0 and empty["pages"] == 0 and empty["page"] == 1
    assert empty["filters"]["q"] == "Đồ bơi"
    unbounded = await catalog.search_products(SearchQuery(q="Đồ bơi"))
    upper = await catalog.search_products(SearchQuery(q="Đồ bơi", max_price=300_000))
    assert unbounded["total"] == 14 and upper["total"] == 13


class DiscountFixtureRepository(FixtureRepository):
    def __init__(self, category_key, prices):
        super().__init__(category_key)
        self.rows = [
            SimpleNamespace(
                product_key=uuid4(), product_id=product_id, product_name=f"Đồ bơi {product_id}",
                product_description=None, product_created_at=datetime.now(UTC), image=None,
                product_gender_key=uuid4(), gender_name="Nữ",
                variant_keys=(), variant_size_names=(), size_keys=(), sellable_size_keys=(),
                min_price=price, max_price=price,
            )
            for product_id, price in prices.items()
        ]

    async def storefront_product_rows(self, db):
        return self.rows


# UC-10 AC-4: Đổi tiêu chí sắp xếp sang Giá tăng dần căn cứ theo giá sau khuyến mãi
# UC-10 AC-6: Hiển thị giá thấp nhất theo size và giá khuyến mãi trên thẻ sản phẩm
# UC-11 AC-6: Đổi tiêu chí sắp xếp theo giá tăng dần và giảm dần có phân trang 12 sp/trang và khóa phụ product_id ASC
def test_uc10_ac4_ac6_uc11_ac6_price_sort_and_card_use_sale_price(monkeypatch):
    from app.modules.promotion import facade as promotion

    prices = {"SP-0001": 200_000, "SP-0002": 300_000}
    prices.update({f"SP-{index:04}": 250_000 for index in range(3, 16)})
    repository = DiscountFixtureRepository(uuid4(), prices)
    discounted = next(row.product_key for row in repository.rows if row.product_id == "SP-0002")

    async def half_price(db, product_keys):
        return {discounted: {"discount_percentage": Decimal("50")}}

    monkeypatch.setattr(promotion, "product_promotions_for_products", half_price)
    asyncio.run(check_sale_price_order(CatalogService(session, repository)))


async def check_sale_price_order(catalog):
    ascending = await catalog.search_products(SearchQuery(q="Đồ bơi", sort="price_asc"))
    assert [item.product_id for item in ascending["items"]] == [
        "SP-0002", "SP-0001", *(f"SP-{index:04}" for index in range(3, 13)),
    ]
    card = ascending["items"][0]
    assert (card.price, card.sale_price, card.discount_percent) == (300_000, 150_000, Decimal("50"))

    descending = await catalog.search_products(SearchQuery(q="Đồ bơi", sort="price_desc", page=2))
    assert [item.product_id for item in descending["items"]] == ["SP-0015", "SP-0001", "SP-0002"]

    cheap = await catalog.search_products(SearchQuery(q="Đồ bơi", max_price=150_000))
    assert [item.product_id for item in cheap["items"]] == ["SP-0002"]
    assert cheap["price_filter"] == {"min": 150_000, "max": 250_000}


@pytest.mark.parametrize("sort", [None, "price_asc"])
# UC-10 AC-35: Sản phẩm còn hàng đứng trước trong danh mục
# UC-11 AC-29: Sản phẩm còn hàng đứng trước khi tìm kiếm
def test_uc10_ac35_uc11_ac29_in_stock_first(monkeypatch, sort):
    from app.modules.promotion import facade as promotion

    repository = DiscountFixtureRepository(uuid4(), {"SP-0001": 300_000, "SP-0002": 100_000})
    in_stock, sold_out = repository.rows
    in_stock.product_created_at = datetime(2026, 11, 1, tzinfo=UTC)
    sold_out.product_created_at = datetime(2026, 11, 10, tzinfo=UTC)
    for row in repository.rows:
        row.variant_keys = (uuid4(),)
        row.variant_size_names = ("M",)

    async def stock(db, keys):
        return {in_stock.variant_keys[0]: 1, sold_out.variant_keys[0]: 0}

    async def no_promotions(db, keys):
        return {}

    monkeypatch.setattr(service, "get_stock", stock)
    monkeypatch.setattr(promotion, "product_promotions_for_products", no_promotions)
    catalog = CatalogService(session, repository)
    for filters in ({"category": ["Đồ bơi"]}, {"q": "Đồ bơi"}):
        page = asyncio.run(catalog.search_products(SearchQuery(sort=sort, **filters)))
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
    catalog = CatalogService(session, repository=FixtureRepository(uuid4()))
    monkeypatch.setitem(app.state._state, "catalog", catalog)
    with TestClient(app, base_url="https://testserver") as client:
        response = client.get("/api/v1/catalog/search", params={"category": "Đồ bơi", "page": page})
    assert response.status_code == 200
    assert response.context["page"] == 1
    assert len(response.context["items"]) == 12
    assert response.context["items"][0].product_id == "SP-0001"


# UC-10 AC-36: Sản phẩm thuộc nhiều danh mục hoặc chưa thuộc danh mục nào
def test_uc10_ac36_filters_multi_category_and_uncategorized_products(pr25, catalog_product):
    tag = uuid4().hex
    first = f"Bikini {tag}"
    second = f"Đồ bơi {tag}"
    linked = catalog_product(f"Bikini đa danh mục {tag}", first, "Nữ")
    unlinked = catalog_product(f"Bikini chưa phân loại {tag}", second, "Nữ")
    pr25.sql("DELETE FROM catalog.product_category WHERE product_category_product_key = $1", unlinked.key)
    pr25.sql("""
        INSERT INTO catalog.product_category (product_category_product_key, product_category_category_key)
        VALUES ($1, $2)
    """, linked.key, unlinked.category_key)
    try:
        catalog = CatalogService(pr25.sessions)
        for categories in ([first], [second], [first, second]):
            listing = asyncio.run(catalog.search_products(SearchQuery(q=tag, category=categories)))
            assert listing["total"] == 1
            assert [item.product_id for item in listing["items"]] == [linked.id]
        listing = asyncio.run(catalog.search_products(SearchQuery(q=tag)))
        assert {item.product_id for item in listing["items"]} == {linked.id, unlinked.id}
    finally:
        pr25.sql("""
            DELETE FROM catalog.product_category
            WHERE product_category_product_key = $1 AND product_category_category_key = $2
        """, linked.key, unlinked.category_key)
