"""Tầng Service của module catalog: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Lấy thông tin biến thể và giá bán hiện tại (cho shopping, ordering).
- Kiểm tra sản phẩm / biến thể đang bán.
"""

from app.modules.catalog import repository
from app.modules.catalog.home_sample import HOME_PAGE
from app.modules.catalog.schemas import HomePage


async def get_cart_variants(db, variant_keys):
    return await repository.find_cart_variants(db, variant_keys)


def get_home_page() -> HomePage:
    return HOME_PAGE


async def invoice_variant_details(db, variant_keys):
    """Lấy thông tin catalog cần chụp vào hóa đơn cho các dòng đơn."""
    return await repository.invoice_variant_details(db, variant_keys)


async def active_product_key(db, product_id: str):
    """Trả khóa sản phẩm đang bán cho promotion; catalog vẫn sở hữu truy vấn."""
    return await repository.active_product_key(db, product_id)


async def active_products_for_promotion(db):
    """Return only active products available for a new product promotion."""
    return await repository.active_products_for_promotion(db)


async def product_ids_by_keys(db, product_keys):
    return await repository.product_ids_by_keys(db, product_keys)
