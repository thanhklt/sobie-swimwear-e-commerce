"""Kiểm tra các tiêu chí sắp xếp và lọc của UC-10 và UC-11."""

import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import ProductListQuery, SearchQuery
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
        self.filters = {}

    async def list_taxonomy(self, db, kind):
        return [{"key": self.category_key, "name": "Đồ bơi"}] if kind == "categories" else []

    async def search_products(self, db, filters, *, staff=False):
        self.filters = dict(filters)
        return [
            {
                "product_id": f"SP-{index:04}",
                "product_name": f"Đồ bơi {index}",
                "image": None,
                "min_price": 300_000 if index < 14 else 500_000,
                "max_price": 500_000,
            }
            for index in range(1, 15)
        ]


@asynccontextmanager
async def session():
    yield None


def test_uc10_ac29_uc11_ac18_empty_and_boundary_prices():
    query = ProductListQuery(min_price="", max_price="")
    assert (query.min_price, query.max_price) == (None, None)

    boundaries = ProductListQuery(min_price="0", max_price="999999999999")
    assert (boundaries.min_price, boundaries.max_price) == (0, 999_999_999_999)


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [("-1", ""), ("1.5", ""), ("abc", ""), ("1000000000000", ""), ("400000", "300000")],
)
def test_uc10_ac29_uc11_ac18_invalid_price_bounds(minimum, maximum):
    with pytest.raises(ValidationError):
        ProductListQuery(min_price=minimum, max_price=maximum)


def test_uc10_ac28_uc11_ac17_19_filter_by_card_price_before_pagination():
    asyncio.run(check_card_price_filter())


async def check_card_price_filter():
    category_key = uuid4()
    repository = FixtureRepository(category_key)
    catalog = CatalogService(session, repository)
    inclusive = ProductListQuery(min_price=300_000, max_price=300_000, gender_key=uuid4())
    first = await catalog.list_category_products(category_key, inclusive)
    second = await catalog.list_category_products(category_key, inclusive.model_copy(update={"page": 2}))
    assert (first["total"], first["pages"], len(first["items"]), len(second["items"])) == (13, 2, 12, 1)
    assert first["price_filter"] == {"min": 300_000, "max": 500_000}
    assert second["items"][0].product_id == "SP-0013"
    assert second["filters"]["min_price"] == 300_000
    assert repository.filters == {"sort": "newest", "category_key": category_key}

    empty = await catalog.search_products(SearchQuery(q="Đồ bơi", min_price=400_000, max_price=499_999))
    assert empty["total"] == 0 and empty["pages"] == 0 and empty["page"] == 1
    assert repository.filters == {"q": "Đồ bơi", "sort": "newest"}
    unbounded = await catalog.search_products(SearchQuery(q="Đồ bơi"))
    upper = await catalog.search_products(SearchQuery(q="Đồ bơi", max_price=300_000))
    assert unbounded["total"] == 14 and upper["total"] == 13
