"""Tầng Service của module catalog."""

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
