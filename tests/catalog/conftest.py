from contextlib import ExitStack

import pytest


@pytest.fixture
def catalog_product(pr25):
    with ExitStack() as cleanup:
        def taxonomy_key(table, name):
            inserted = pr25.sql(f"""
                INSERT INTO catalog.{table} ({table}_name) VALUES ($1)
                ON CONFLICT ({table}_name) DO NOTHING RETURNING {table}_key
            """, name)
            if inserted:
                key = inserted[0][0]
                cleanup.callback(pr25.sql, f"DELETE FROM catalog.{table} WHERE {table}_key = $1", key)
                return key
            return pr25.sql(f"SELECT {table}_key FROM catalog.{table} WHERE {table}_name = $1", name)[0][0]

        def product(name, category, gender, *, size="S", price=300_000, collections=()):
            item = pr25.product(variants=((size, price, 5, "ACTIVE"),))
            item.category_key = taxonomy_key("category", category)
            item.gender_key = taxonomy_key("gender", gender)
            for collection in collections:
                collection_key = taxonomy_key("collection", collection)
                pr25.sql("""
                    INSERT INTO catalog.product_collection (
                        product_collection_product_key, product_collection_collection_key
                    ) VALUES ($1, $2)
                """, item.key, collection_key)
                cleanup.callback(pr25.sql, """
                    DELETE FROM catalog.product_collection
                    WHERE product_collection_product_key = $1 AND product_collection_collection_key = $2
                """, item.key, collection_key)
            old_category, old_gender = pr25.sql("""
                SELECT product_category_key, product_gender_key
                FROM catalog.product WHERE product_key = $1
            """, item.key)[0]
            cleanup.callback(pr25.sql, """
                UPDATE catalog.product
                SET product_category_key = $2, product_gender_key = $3
                WHERE product_key = $1
            """, item.key, old_category, old_gender)
            pr25.sql("""
                UPDATE catalog.product
                SET product_name = $2, product_category_key = $3, product_gender_key = $4
                WHERE product_key = $1
            """, item.key, name, item.category_key, item.gender_key)
            return item

        yield product
