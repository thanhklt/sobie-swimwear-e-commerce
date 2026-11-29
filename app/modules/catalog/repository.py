"""Tầng Repository của module catalog."""

from sqlalchemy import bindparam, text

_INVOICE_VARIANTS = text("""
    SELECT v.variant_key, v.variant_id, p.product_name, c.color_name, s.size_name
    FROM catalog.variant v
    JOIN catalog.product p ON p.product_key = v.variant_product_key
    JOIN catalog.color c ON c.color_key = v.variant_color_key
    JOIN catalog.size s ON s.size_key = v.variant_size_key
    WHERE v.variant_key IN :variant_keys
""").bindparams(bindparam("variant_keys", expanding=True))


async def find_cart_variants(db, variant_keys):
    rows = await db.execute(
        text("""
            SELECT v.variant_key, v.variant_id, p.product_name,
                   (v.variant_status = 'ACTIVE' AND p.product_status = 'ACTIVE'
                    AND v.variant_sell_price IS NOT NULL) AS sellable
            FROM catalog.variant v
            JOIN catalog.product p ON p.product_key = v.variant_product_key
            WHERE v.variant_key = ANY(:variant_keys)
        """),
        {"variant_keys": list(variant_keys)},
    )
    return {row.variant_key: row for row in rows}


async def invoice_variant_details(db, variant_keys):
    if not variant_keys:
        return {}
    result = await db.exec(_INVOICE_VARIANTS, params={"variant_keys": variant_keys})
    return {row["variant_key"]: dict(row) for row in result.mappings().all()}
