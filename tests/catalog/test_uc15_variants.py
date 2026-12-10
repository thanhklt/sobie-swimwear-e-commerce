PRODUCTS = "/api/v1/catalog/staff/products"


def size_keys(pr25, names):
    keys, created = [], []
    for name in names:
        rows = pr25.sql(
            "INSERT INTO catalog.size (size_name) VALUES ($1) ON CONFLICT DO NOTHING RETURNING size_key", name,
        )
        if rows:
            created.append(rows[0][0])
            keys.append(rows[0][0])
        else:
            keys.append(pr25.sql("SELECT size_key FROM catalog.size WHERE size_name = $1", name)[0][0])
    return keys, created


# UC-15 AC-2: Sinh mã SKU tự nhiên chuẩn hóa — tên size có ký tự ngoài chữ và số
def test_uc15_ac2_sku_keeps_only_letters_and_digits(pr25):
    product = pr25.product(status="INACTIVE")
    keys, created = size_keys(pr25, ("XL (5Y)", "55-60CM", "OSFA / Black"))
    try:
        response = pr25.staff_client().post(
            f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin,
            data={"size_key": [str(key) for key in keys]},
        )
        assert response.status_code == 303, response.text
        rows = pr25.sql(
            "SELECT variant_id FROM catalog.variant WHERE variant_product_key = $1 ORDER BY variant_id", product.key,
        )
        assert [row[0] for row in rows] == [
            f"{product.id}-5560CM", f"{product.id}-OSFABLACK", f"{product.id}-XL5Y",
        ]
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", product.key)
        for key in created:
            pr25.sql("DELETE FROM catalog.size WHERE size_key = $1", key)
