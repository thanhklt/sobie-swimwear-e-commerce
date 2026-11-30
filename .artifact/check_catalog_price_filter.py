"""Check approved UC-10/11 price validation and pagination using fixture data."""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import ProductListQuery, SearchQuery
from app.modules.catalog.service import CatalogService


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


def check_validation():
    assert ProductListQuery(min_price="", max_price="").model_dump(include={"min_price", "max_price"}) == {
        "min_price": None, "max_price": None,
    }
    boundaries = ProductListQuery(min_price="0", max_price="999999999999")
    assert (boundaries.min_price, boundaries.max_price) == (0, 999_999_999_999)

    for minimum, maximum in (
        ("-1", ""), ("1.5", ""), ("abc", ""), ("1000000000000", ""), ("400000", "300000"),
    ):
        try:
            ProductListQuery(min_price=minimum, max_price=maximum)
        except ValidationError:
            continue
        raise AssertionError((minimum, maximum))


async def check_filter():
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


if __name__ == "__main__":
    check_validation()
    asyncio.run(check_filter())
    print("Price validation, inclusive bounds, unknown filter handling and pagination passed")
