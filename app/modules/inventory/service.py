"""Tầng Service của module inventory: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Đọc tồn kho theo biến thể (cho catalog, shopping, reporting).
- Trừ / cộng tồn trong transaction của bên gọi (cho ordering).
"""

from app.modules.inventory import repository


async def get_stock(db, variant_keys):
    """Đọc tồn kho hiện tại để hiển thị trên trang sản phẩm."""
    return await repository.find_stock_quantities(db, variant_keys)


async def get_stock_for_cart_merge(db, variant_keys):
    return await repository.lock_stock_quantities(db, variant_keys)


async def lock_stock_for_order(db, variant_keys):
    """Khóa tồn kho để kiểm tra và trừ tồn trong transaction tạo đơn."""
    return await repository.lock_stock_for_update(db, variant_keys)


# UC-35 Tự cộng lại tồn kho khi giao không thành công — Nhận biết tồn chuyển từ 0 lên dương (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    stock_restored = False
    for variant_key, quantity in variant_lines:
        if await repository.restore_variant_stock(db, variant_key, quantity):
            stock_restored = True
    return stock_restored


async def deduct_stock(db, variant_key, quantity: int) -> None:
    """Trừ tồn trong transaction của caller (ordering đặt hàng)."""
    await repository.deduct_variant_stock(db, variant_key, quantity)


async def get_cost_price(db, variant_key):
    return await repository.cost_price_for_variant(db, variant_key)
