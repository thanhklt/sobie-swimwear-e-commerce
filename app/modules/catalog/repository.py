"""Tầng Repository của module catalog: truy vấn các bảng do module sở hữu:
- catalog.category
- catalog.collection
- catalog.gender
- catalog.size
- catalog.product
- catalog.product_collection
- catalog.variant
- catalog.gallery

Không truy vấn bảng của module khác.
"""

from sqlalchemy import text

from app.modules.catalog.schemas import CatalogGroupKind


def _product_cards_query(condition: str):
    """Tạo câu truy vấn dùng chung từ điều kiện cố định của repository."""
    return text(f"""
        SELECT p.product_id, p.product_name, image.gallery_url, prices.minimum_price
        FROM catalog.product p
        LEFT JOIN LATERAL (
            SELECT g.gallery_url
            FROM catalog.gallery g
            WHERE g.gallery_product_key = p.product_key
            ORDER BY g.gallery_order_no, g.gallery_key
            LIMIT 1
        ) image ON TRUE
        LEFT JOIN LATERAL (
            SELECT MIN(v.variant_sell_price) AS minimum_price
            FROM catalog.variant v
            WHERE v.variant_product_key = p.product_key AND v.variant_status = 'ACTIVE'
        ) prices ON TRUE
        WHERE p.product_status = 'ACTIVE' AND ({condition})
        ORDER BY p.product_id
    """)


_ACCESSORY_FILTER = """
    p.product_category_key = (
        SELECT category_key FROM catalog.category WHERE category_name = 'Phụ kiện'
    )
"""
_ALL_ACCESSORY_CARDS = _product_cards_query(_ACCESSORY_FILTER)
_ACCESSORY_CARDS = _product_cards_query(_ACCESSORY_FILTER + " AND p.product_name ILIKE ANY(:name_patterns)")
_GROUP_PRODUCT_CARDS = {
    "danh-muc": _product_cards_query("p.product_category_key = :group_key"),
    "bo-suu-tap": _product_cards_query("""
        EXISTS (
            SELECT 1 FROM catalog.product_collection pc
            WHERE pc.product_collection_product_key = p.product_key
              AND pc.product_collection_collection_key = :group_key
        )
    """),
}
_GROUP_NAMES = {
    "danh-muc": text("""
        SELECT category_name FROM catalog.category WHERE category_key = :group_key
    """),
    "bo-suu-tap": text("""
        SELECT collection_name FROM catalog.collection WHERE collection_key = :group_key
    """),
}


async def find_product(db, product_id: str):
    rows = await db.execute(text("""
        SELECT p.product_key, p.product_id, p.product_name, p.product_description,
               c.category_key, c.category_name, g.gender_name
        FROM catalog.product p
        JOIN catalog.category c ON c.category_key = p.product_category_key
        JOIN catalog.gender g ON g.gender_key = p.product_gender_key
        WHERE p.product_id = :product_id AND p.product_status = 'ACTIVE'
    """), {"product_id": product_id})
    return rows.one_or_none()


async def find_product_key(db, product_id: str, *, include_inactive: bool):
    rows = await db.execute(text("""
        SELECT product_key
        FROM catalog.product
        WHERE product_id = :product_id AND (product_status = 'ACTIVE' OR :include_inactive)
        FOR SHARE
    """), {"product_id": product_id, "include_inactive": include_inactive})
    return rows.scalar_one_or_none()


async def find_product_images(db, product_key):
    rows = await db.execute(text("""
        SELECT gallery_url
        FROM catalog.gallery
        WHERE gallery_product_key = :product_key
        ORDER BY gallery_order_no, gallery_key
    """), {"product_key": product_key})
    return tuple(rows.scalars())


async def find_product_variants(db, product_key):
    rows = await db.execute(text("""
        SELECT v.variant_key, v.variant_status, v.variant_sell_price,
               s.size_name
        FROM catalog.variant v
        JOIN catalog.size s ON s.size_key = v.variant_size_key
        WHERE v.variant_product_key = :product_key
        ORDER BY CASE split_part(s.size_name, ' ', 1)
            WHEN 'XXS' THEN 1 WHEN 'XS' THEN 2 WHEN 'S' THEN 3
            WHEN 'M' THEN 4 WHEN 'L' THEN 5 WHEN 'XL' THEN 6
            WHEN '2XL' THEN 7 WHEN 'XXL' THEN 7 WHEN '3XL' THEN 8
            ELSE 9 END, length(s.size_name), s.size_name, v.variant_id
    """), {"product_key": product_key})
    return rows.all()


async def list_accessories(db):
    rows = await db.execute(text("""
        SELECT p.product_id, p.product_name
        FROM catalog.product p
        JOIN catalog.category c ON c.category_key = p.product_category_key
        WHERE c.category_name = 'Phụ kiện' AND p.product_status = 'ACTIVE'
        ORDER BY p.product_id
    """))
    return rows.all()


async def list_accessories_by_group(db, name_patterns: tuple[str, ...]):
    rows = await db.execute(_ACCESSORY_CARDS, {"name_patterns": list(name_patterns)})
    return rows.all()


async def list_accessory_cards(db):
    rows = await db.execute(_ALL_ACCESSORY_CARDS)
    return rows.all()


async def list_navigation_groups(db):
    rows = await db.execute(text("""
        SELECT c.category_key AS group_key, c.category_name AS name, 'danh-muc' AS kind
        FROM catalog.category c
        WHERE EXISTS (
            SELECT 1 FROM catalog.product p
            WHERE p.product_category_key = c.category_key AND p.product_status = 'ACTIVE'
        )
        UNION ALL
        SELECT c.collection_key, c.collection_name, 'bo-suu-tap'
        FROM catalog.collection c
        WHERE EXISTS (
            SELECT 1
            FROM catalog.product_collection pc
            JOIN catalog.product p ON p.product_key = pc.product_collection_product_key
            WHERE pc.product_collection_collection_key = c.collection_key
              AND p.product_status = 'ACTIVE'
        )
        ORDER BY kind, name, group_key
    """))
    return rows.all()


async def find_group_name(db, kind: CatalogGroupKind, group_key):
    result = await db.execute(_GROUP_NAMES[kind], {"group_key": group_key})
    return result.scalar_one_or_none()


async def list_group_products(db, kind: CatalogGroupKind, group_key):
    rows = await db.execute(_GROUP_PRODUCT_CARDS[kind], {"group_key": group_key})
    return rows.all()


async def find_cart_variants(db, variant_keys):
    rows = await db.execute(text("""
        SELECT v.variant_key, v.variant_id, p.product_name, s.size_name,
               (v.variant_status = 'ACTIVE' AND p.product_status = 'ACTIVE'
                AND v.variant_sell_price IS NOT NULL) AS sellable
        FROM catalog.variant v
        JOIN catalog.product p ON p.product_key = v.variant_product_key
        JOIN catalog.size s ON s.size_key = v.variant_size_key
        WHERE v.variant_key = ANY(:variant_keys)
    """), {"variant_keys": list(variant_keys)})
    return {row.variant_key: row for row in rows}
