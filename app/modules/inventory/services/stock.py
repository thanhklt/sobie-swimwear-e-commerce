"""Xem tồn kho (UC-39) và hoàn tồn khi giao không thành công (UC-35)."""

from uuid import UUID

from app.modules.catalog import facade as catalog
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.services._database import _database


_PRODUCTS_PER_PAGE = 8


# UC-39 Xem tồn kho — Đọc số lượng hiện tại và đánh dấu tồn kho thấp (specs/use-cases/inventory/UC-39-view-stock.md)
async def list_stock(
    session_factory,
    *, status: str = "", q: str = "", category_key: UUID | None = None,
    page: int = 1, sort: str = "name_asc", low_stock: bool = False,
) -> dict:
    if low_stock and not status:
        status = "warning"
    async with _database(session_factory) as db:
        categories = await catalog.inventory_categories(db)
        if category_key is not None and category_key not in {row["category_key"] for row in categories}:
            raise InventoryError("Danh mục không hợp lệ")
        products, total = await catalog.inventory_products(
            db, q=q, category_key=category_key, sort=sort, status=status,
            offset=(page - 1) * _PRODUCTS_PER_PAGE, limit=_PRODUCTS_PER_PAGE,
        )
        return dict(
            products=products, total=total, page=page, page_size=_PRODUCTS_PER_PAGE,
            categories=categories, category_names={c["category_key"]: c["category_name"] for c in categories},
            q=q.strip(), category_key=category_key, sort=sort, status=status,
        )


# UC-35 Tự cộng lại tồn kho khi giao không thành công — Nhận biết tồn chuyển từ 0 lên dương (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    stock_restored = False
    for variant_key, quantity in sorted(variant_lines):
        if await catalog.restore_stock(db, variant_key, quantity):
            stock_restored = True
    return stock_restored
