"""Xem tồn kho (UC-39) và hoàn tồn khi giao không thành công (UC-35)."""

from uuid import UUID

from app.modules.catalog import facade as catalog
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.services._database import _PAGE_SIZE, _database, _page


LOW_STOCK_THRESHOLD = 5


# UC-39 Xem tồn kho — Đọc số lượng hiện tại và đánh dấu tồn kho thấp (specs/use-cases/inventory/UC-39-view-stock.md)
async def list_stock(
    session_factory,
    *, mode: str = "list", status: str = "", q: str = "", category_key: UUID | None = None, page: int = 1, sort: str = "name_asc", low_stock: bool = False,
) -> dict:
    offset = _page(page)
    async with _database(session_factory) as db:
        categories = await catalog.inventory_categories(db)
        if category_key is not None and category_key not in {row["category_key"] for row in categories}:
            raise InventoryError("Danh mục không hợp lệ")
        if mode == "products":
            products, total = await catalog.inventory_products(
                db, q=q, category_key=category_key, sort=sort, status=status,
                offset=(page - 1) * 8, limit=8,
            )
            return dict(mode=mode, products=products, total=total, page=page, page_size=8,
                        categories=categories, category_names={c["category_key"]: c["category_name"] for c in categories},
                        q=q.strip(), category_key=category_key, sort=sort, status=status)
        variants, total = await catalog.list_inventory_variants(db, q=q, category_key=category_key,
                                                               offset=offset, limit=_PAGE_SIZE, sort=sort,
                                                               max_quantity=LOW_STOCK_THRESHOLD if low_stock else None)
        rows = [
            variant | {"is_low_stock": variant["quantity"] <= LOW_STOCK_THRESHOLD}
            for variant in variants
        ]
        return dict(mode=mode, stocks=rows, total=total, page=page, page_size=_PAGE_SIZE, q=q.strip(),
                    category_key=category_key, categories=categories, sort=sort, low_stock=low_stock)


# UC-35 Tự cộng lại tồn kho khi giao không thành công — Nhận biết tồn chuyển từ 0 lên dương (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    stock_restored = False
    for variant_key, quantity in sorted(variant_lines):
        if await catalog.restore_stock(db, variant_key, quantity):
            stock_restored = True
    return stock_restored
