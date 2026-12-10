from contextlib import ExitStack

import pytest


@pytest.fixture
def catalog_product(pr25):
    with ExitStack() as cleanup:
        def taxonomy_key(table, name, size_type="APPAREL"):
            columns, placeholders, values = f"{table}_name", "$1", (name,)
            if table == "category":
                columns += ", category_size_type"
                placeholders += ", $2"
                values += (size_type,)
            if table == "collection":
                columns += ", collection_banner_image_url"
                placeholders += ", $2"
                values += ("/static/images/collections/he-2026.jpg",)
            inserted = pr25.sql(f"""
                INSERT INTO catalog.{table} ({columns}) VALUES ({placeholders})
                ON CONFLICT ({table}_name) DO NOTHING RETURNING {table}_key
            """, *values)
            if inserted:
                key = inserted[0][0]
                cleanup.callback(pr25.sql, f"DELETE FROM catalog.{table} WHERE {table}_key = $1", key)
                return key
            return pr25.sql(f"SELECT {table}_key FROM catalog.{table} WHERE {table}_name = $1", name)[0][0]

        def product(name, category, gender, *, size="S", price=300_000, collections=()):
            item = pr25.product(variants=((size, price, 5),))
            original_category = item.category_key
            size_type = "FREE" if size == "Free size" else "SHOES" if size.isdecimal() else "APPAREL"
            item.category_key = taxonomy_key("category", category, size_type)
            cleanup.callback(
                pr25.sql, "UPDATE catalog.product SET product_category_key = $2 WHERE product_key = $1",
                item.key, original_category,
            )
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
            pr25.sql("""
                UPDATE catalog.product
                SET product_name = $2, product_gender_key = $3, product_category_key = $4
                WHERE product_key = $1
            """, item.key, name, item.gender_key, item.category_key)
            return item

        yield product


@pytest.fixture
def empty_home_collection_slots(pr25):
    existing = pr25.sql("""
        UPDATE catalog.collection SET collection_home_order_no = NULL
        FROM (
            SELECT collection_key, collection_home_order_no AS position FROM catalog.collection
            WHERE collection_home_order_no IS NOT NULL
        ) AS selected
        WHERE catalog.collection.collection_key = selected.collection_key
        RETURNING selected.collection_key, selected.position
    """)
    try:
        yield
    finally:
        for key, position in existing:
            pr25.sql("""
                UPDATE catalog.collection SET collection_home_order_no = $2 WHERE collection_key = $1
            """, key, position)
