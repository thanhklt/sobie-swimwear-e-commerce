"""Build a replacement catalog-only demo seed from the product data in seed.sql.

Generates .artifact/catalog-demo-seed.sql for review; does not connect to a DB.
The generated SQL replaces data only in the explicitly named catalog_demo DB.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
source = (Path(__file__).with_name("seed.sql")).read_text(encoding="utf-8-sig")
body = "CREATE TEMP TABLE sobie_import_products" + source.split("CREATE TEMP TABLE sobie_import_products", 1)[1]
body = body.rsplit("COMMIT;", 1)[0]
variant_marker = "INSERT INTO catalog.variant (variant_id, variant_product_key, variant_size_key, variant_sell_price)"
body = body[:body.index(variant_marker)]
category_marker = "INSERT INTO catalog.category (category_name)"
body = body.replace(category_marker, """INSERT INTO catalog.gender (gender_name)
SELECT DISTINCT gender_name FROM sobie_import_products;

""" + category_marker, 1)

prefix = """-- Replacement dev/demo data. NEVER run against production.
-- Reuses the 100 product names, prices and galleries already tracked in seed.sql.
BEGIN;
SET LOCAL TIME ZONE 'UTC';
DO $guard$
DECLARE tables text;
BEGIN
  IF current_database() <> 'catalog_demo' THEN
    RAISE EXCEPTION 'This replacement seed only supports catalog_demo';
  END IF;
  SELECT string_agg(format('%I.%I', schemaname, tablename), ', ')
  INTO tables FROM pg_tables
  WHERE schemaname IN ('identity','catalog','inventory','shopping','ordering','payment','promotion');
  EXECUTE 'TRUNCATE TABLE ' || tables || ' RESTART IDENTITY CASCADE';
END $guard$;

"""
suffix = """
-- Legacy demo schema still requires color. This neutral fixture label does not
-- claim that the photo has any particular color; the current schema uses size only.
DO $variants$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema='catalog' AND table_name='variant'
               AND column_name='variant_color_key') THEN
    INSERT INTO catalog.color(color_name) VALUES ('Theo ảnh (demo)');
    INSERT INTO catalog.variant
      (variant_id, variant_product_key, variant_size_key, variant_color_key, variant_sell_price)
    SELECT p.product_id || '-DEMO-' || i.size_code, p.product_key, s.size_key, c.color_key, i.sell_price
    FROM sobie_import_variants i
    JOIN catalog.product p ON p.product_id=i.product_id
    JOIN catalog.size s ON s.size_name=i.size_name
    CROSS JOIN catalog.color c WHERE c.color_name='Theo ảnh (demo)';
  ELSE
    INSERT INTO catalog.variant
      (variant_id, variant_product_key, variant_size_key, variant_sell_price)
    SELECT p.product_id || '-' || i.size_code, p.product_key, s.size_key, i.sell_price
    FROM sobie_import_variants i
    JOIN catalog.product p ON p.product_id=i.product_id
    JOIN catalog.size s ON s.size_name=i.size_name;
  END IF;
END $variants$;

INSERT INTO catalog.collection(collection_name) VALUES ('Catalog demo');
INSERT INTO catalog.product_collection
SELECT p.product_key, c.collection_key FROM catalog.product p CROSS JOIN catalog.collection c;
INSERT INTO inventory.stock(stock_variant_key, stock_quantity, stock_cost_price)
SELECT variant_key, 0, 0 FROM catalog.variant;

DO $check$
BEGIN
  IF (SELECT count(*) FROM catalog.product) <> 100 THEN
    RAISE EXCEPTION 'Expected exactly 100 demo products';
  END IF;
  IF EXISTS (SELECT 1 FROM catalog.product p WHERE
      NOT EXISTS (SELECT 1 FROM catalog.gallery g WHERE g.gallery_product_key=p.product_key AND g.gallery_order_no=1)
      OR NOT EXISTS (SELECT 1 FROM catalog.variant v WHERE v.variant_product_key=p.product_key AND v.variant_status='ACTIVE' AND v.variant_sell_price>0)) THEN
    RAISE EXCEPTION 'Every demo product must have a cover image and a priced ACTIVE variant';
  END IF;
  IF (SELECT count(*) FROM inventory.stock) <> (SELECT count(*) FROM catalog.variant) THEN
    RAISE EXCEPTION 'Missing initial stock row';
  END IF;
END $check$;
COMMIT;
"""
output = root / ".artifact" / "catalog-demo-seed.sql"
output.parent.mkdir(exist_ok=True)
output.write_text(prefix + body + suffix, encoding="utf-8")
print(output)
