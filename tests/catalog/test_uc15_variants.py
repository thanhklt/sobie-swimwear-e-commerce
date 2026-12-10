PRODUCTS = "/api/v1/catalog/staff/products"


# UC-15 AC-2: Sinh mã SKU tự nhiên chuẩn hóa
def test_uc15_ac2_sku_keeps_only_letters_and_digits(pr25):
    category = pr25.sql("SELECT category_key FROM catalog.category WHERE category_name = 'Kính bơi'")[0][0]
    product = pr25.product(status="INACTIVE", category_key=category)
    key = pr25.sql("SELECT size_key FROM catalog.size WHERE size_name = 'Free size'")[0][0]
    try:
        response = pr25.staff_client().post(
            f"{PRODUCTS}/{product.key}/variants", headers=pr25.origin, data={"size_key": str(key)},
        )
        assert response.status_code == 303, response.text
        rows = pr25.sql("SELECT variant_id FROM catalog.variant WHERE variant_product_key = $1", product.key)
        assert [row[0] for row in rows] == [f"{product.id}-FREESIZE"]
    finally:
        pr25.sql("DELETE FROM catalog.variant WHERE variant_product_key = $1", product.key)


# UC-15 AC-26: Chỉ thêm biến thể đúng loại size
def test_uc15_ac26_rejects_batch_with_out_of_type_size(pr25):
    product = pr25.product(status="INACTIVE")
    client = pr25.staff_client()
    url = f"{PRODUCTS}/{product.key}"
    sizes = dict(pr25.sql("SELECT size_name, size_key FROM catalog.size WHERE size_name IN ('S', '36')"))
    page = client.get(f"{url}/edit")
    assert page.status_code == 200
    assert f'name="size_key" value="{sizes["S"]}"' in page.text
    assert f'name="size_key" value="{sizes["36"]}"' not in page.text
    response = client.post(f"{url}/variants", headers=pr25.origin, data={
        "size_key": [str(sizes["S"]), str(sizes["36"])],
    })
    assert response.status_code == 400
    assert "Size đã chọn không thuộc loại size của danh mục" in response.text
    assert not pr25.sql("SELECT 1 FROM catalog.variant WHERE variant_product_key = $1", product.key)
