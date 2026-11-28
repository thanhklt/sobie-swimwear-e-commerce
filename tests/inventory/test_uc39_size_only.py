"""UC-39 AC-1: metadata và UI tồn kho với schema chỉ có size."""

import asyncio
import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import service as catalog
from app.shared.web.rendering import register_templates, templates

register_templates("inventory", Path(__file__).resolve().parents[2] / "app/modules/inventory/templates/inventory")


def test_uc39_ac1_size_only_metadata_and_stock_display():
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with AsyncSession(engine) as db:
                await db.exec(text("ATTACH DATABASE ':memory:' AS catalog"))
                await db.exec(text("CREATE TABLE catalog.product (product_key TEXT PRIMARY KEY, "
                                   "product_name TEXT, product_category_key TEXT)"))
                await db.exec(text("CREATE TABLE catalog.size (size_key TEXT PRIMARY KEY, size_name TEXT)"))
                await db.exec(text("CREATE TABLE catalog.variant (variant_key TEXT PRIMARY KEY, "
                                   "variant_id TEXT, variant_product_key TEXT, variant_size_key TEXT)"))
                await db.exec(text("INSERT INTO catalog.product VALUES ('p1', 'Áo bơi A', 'c1')"))
                await db.exec(text("INSERT INTO catalog.size VALUES ('s1', 'M'), ('s2', 'L')"))
                await db.exec(text("INSERT INTO catalog.variant VALUES "
                                   "('v1', 'SP-0001-M', 'p1', 's1'), ('v2', 'SP-0001-L', 'p1', 's2')"))
                variants, total = await catalog.list_inventory_variants(db)
                assert total == 2
                assert [(row["variant_id"], row["size_name"]) for row in variants] == [
                    ("SP-0001-L", "L"), ("SP-0001-M", "M"),
                ]
                quantities = {"M": 30, "L": 0}
                stocks = [row | {"stock_quantity": quantities[row["size_name"]],
                                 "is_low_stock": quantities[row["size_name"]] <= 5}
                          for row in variants]
                html = templates.env.get_template("inventory/content.html").render(
                    view="stock", stocks=stocks, categories=[], q="", category_key=None,
                )
                assert not re.search(r'<th\b[^>]*>Màu</th>', html)
                assert re.search(r'<td\b[^>]*>Áo bơi A</td>\s*<td\b[^>]*>M</td>\s*<td\b[^>]*>30</td>', html)
                assert re.search(r'<td\b[^>]*>Áo bơi A</td>\s*<td\b[^>]*>L</td>\s*<td\b[^>]*>0</td>', html)
        finally:
            await engine.dispose()

    asyncio.run(scenario())
