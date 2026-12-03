"""UC-39 AC-1/2/4/9: dữ liệu tồn kho hiện hành trên portal Nhân viên."""

import re


def test_uc39_ac1_ac2_ac4_stock_page_includes_zero_and_inactive(inventory):
    product = inventory.product(status="INACTIVE", variants=[
        ("M", 100_000, 30, "INACTIVE"),
        ("L", 100_000, 0, "INACTIVE"),
    ])
    path = "/api/v1/inventory/staff/stock"
    response = inventory.staff_client().get(path, params={"q": product.id.lower()})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert "HX-Request" in response.headers["Vary"]
    assert not re.search(r"<th[^>]*>Màu</th>", response.text)
    for size, stock in (("M", 30), ("L", 0)):
        assert re.search(
            rf'<td[^>]*>Sobie Test {product.id}</td>\s*<td[^>]*>{size}</td>\s*<td[^>]*>{stock}</td>',
            response.text,
        )
    assert "Tồn kho thấp" in response.text
    assert inventory.guest().get(path).status_code == 303
