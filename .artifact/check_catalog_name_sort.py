"""Compile the catalog name-sort query for PostgreSQL without opening a session."""
import asyncio
import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy.dialects import postgresql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.catalog.repository import CatalogRepository


class CompileOnlySession:
    def __init__(self):
        self.statement = None

    async def exec(self, query):
        self.statement = query.compile(dialect=postgresql.dialect())
        return []


async def check():
    repository = CatalogRepository()
    session = CompileOnlySession()
    for sort, direction in (("name_asc", "ASC"), ("name_desc", "DESC")):
        await repository.search_products(session, {"sort": sort, "q": r"A%_\B", "size_key": uuid4()})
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

    print("PostgreSQL name sort, wildcard escaping and stable product ID order passed")


if __name__ == "__main__":
    asyncio.run(check())
