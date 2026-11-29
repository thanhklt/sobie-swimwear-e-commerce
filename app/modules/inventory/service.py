"""Tầng Service của module inventory."""

from app.modules.inventory import repository


async def get_stock_for_cart_merge(db, variant_keys):
    return await repository.lock_stock_quantities(db, variant_keys)


async def restore_failed_delivery_stock(db, variant_lines):
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    for variant_key, quantity in variant_lines:
        await repository.restore_variant_stock(db, variant_key, quantity)
