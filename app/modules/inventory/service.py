"""Tầng Service của module inventory: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Kiểm tra phiếu nhập đã xác nhận (cho catalog).
- Hoàn tồn trong transaction của bên gọi (cho ordering).
- Đọc tổng tiền nhập theo kỳ (cho reporting).
"""

from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import logging
from uuid import UUID

from pydantic import ValidationError
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.modules.catalog import facade as catalog
from app.modules.inventory import repository
from app.modules.inventory.schemas import PurchaseTotal, ReceiptInput, ReceiptStatus, SupplierInput
from app.database.transaction import transaction

logger = logging.getLogger(__name__)
PAGE_SIZE = 20
LOW_STOCK_THRESHOLD = 5
MAX_QUANTITY = 2_147_483_647


class InventoryError(Exception):
    def __init__(self, message: str, *, status_code: int = 400, field_errors: dict[str, str] | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field_errors = field_errors or {}


@asynccontextmanager
async def _database():
    from app.database.engine import session_factory

    try:
        async with session_factory() as db, transaction(db):
            yield db
    except IntegrityError as exc:
        if any(name in str(exc.orig) for name in ("supplier_name_normalized_uq", "supplier_supplier_name_key")):
            raise InventoryError("Tên nhà cung cấp đã tồn tại", status_code=409,
                                 field_errors={"name": "Tên nhà cung cấp đã tồn tại"}) from exc
        logger.error("Inventory database integrity failure: %s", type(exc).__name__)
        raise InventoryError("Không thể lưu dữ liệu; vui lòng thử lại", status_code=503) from exc
    except (SQLAlchemyError, OSError) as exc:
        logger.error("Inventory database operation failed: %s", type(exc).__name__)
        raise InventoryError("Không thể xử lý dữ liệu; vui lòng thử lại", status_code=503) from exc
    except ValueError as exc:
        code = str(exc)
        if code in {"supplier_code_exhausted", "receipt_code_exhausted"}:
            raise InventoryError("Đã hết dải mã tự nhiên được cấp", status_code=409) from exc
        if code == "supplier_not_found":
            raise InventoryError("Không tìm thấy nhà cung cấp", status_code=404) from exc
        raise


def _page(page: int) -> int:
    if type(page) is not int or page < 1:
        raise InventoryError("Trang không hợp lệ")
    return (page - 1) * PAGE_SIZE


async def _supplier(db, supplier_key: UUID, *, lock: bool = False) -> dict:
    row = await repository.get_supplier(db, supplier_key, lock=lock)
    if row is None:
        raise InventoryError("Không tìm thấy nhà cung cấp", status_code=404)
    return row


async def _receipt(db, receipt_key: UUID, *, lock: bool = False) -> dict:
    row = await repository.get_receipt(db, receipt_key, lock=lock)
    if row is None:
        raise InventoryError("Không tìm thấy phiếu nhập", status_code=404)
    return row


def _draft(receipt: dict) -> None:
    if receipt["goods_receipt_status"] != "DRAFT":
        raise InventoryError("Phiếu không còn ở trạng thái Nháp", status_code=409)


# UC-32 Quản lý nhà cung cấp — Danh sách và tìm kiếm (specs/use-cases/inventory/UC-32-manage-suppliers.md)
async def list_suppliers(*, q: str = "", page: int = 1) -> dict:
    offset = _page(page)
    async with _database() as db:
        suppliers, total = await repository.list_suppliers(db, q=q, offset=offset, limit=PAGE_SIZE)
        return dict(suppliers=suppliers, total=total, page=page, page_size=PAGE_SIZE, q=q.strip())


# UC-32 Quản lý nhà cung cấp — Xem chi tiết (specs/use-cases/inventory/UC-32-manage-suppliers.md)
async def get_supplier(supplier_key: UUID) -> dict:
    async with _database() as db:
        return await _supplier(db, supplier_key)


# UC-32 Quản lý nhà cung cấp — Tạo hoặc cập nhật (specs/use-cases/inventory/UC-32-manage-suppliers.md)
async def save_supplier(data: SupplierInput, *, supplier_key: UUID | None = None) -> dict:
    async with _database() as db:
        if supplier_key is None:
            return await repository.create_supplier(db, **data.model_dump())
        await _supplier(db, supplier_key, lock=True)
        return await repository.update_supplier(db, supplier_key, **data.model_dump())


# UC-32 Quản lý nhà cung cấp — Ngừng hợp tác (specs/use-cases/inventory/UC-32-manage-suppliers.md)
async def deactivate_supplier(supplier_key: UUID) -> None:
    async with _database() as db:
        supplier = await _supplier(db, supplier_key, lock=True)
        if supplier["supplier_status"] != "ACTIVE":
            raise InventoryError("Nhà cung cấp đã ngừng hợp tác", status_code=409)
        await repository.deactivate_supplier(db, supplier_key)


# UC-32 Quản lý nhà cung cấp — Xóa khi chưa có phiếu nhập (specs/use-cases/inventory/UC-32-manage-suppliers.md)
async def delete_supplier(supplier_key: UUID) -> None:
    async with _database() as db:
        await _supplier(db, supplier_key, lock=True)
        if await repository.supplier_has_receipts(db, supplier_key):
            raise InventoryError("Nhà cung cấp đã có phiếu nhập; hãy chọn Ngừng hợp tác", status_code=409)
        await repository.delete_supplier(db, supplier_key)


# UC-33 Lập phiếu nhập — Danh sách phiếu (specs/use-cases/inventory/UC-33-create-goods-receipt.md)
async def list_receipts(*, status: str | None = None, supplier_key: UUID | None = None, page: int = 1) -> dict:
    offset = _page(page)
    if status is not None and status not in {item.value for item in ReceiptStatus}:
        raise InventoryError("Trạng thái phiếu nhập không hợp lệ")
    async with _database() as db:
        if supplier_key is not None:
            await _supplier(db, supplier_key)
        rows, total = await repository.list_receipts(db, status=status, supplier_key=supplier_key,
                                                    offset=offset, limit=PAGE_SIZE)
        suppliers, _ = await repository.list_suppliers(db, limit=None)
        return dict(receipts=rows, total=total, page=page, page_size=PAGE_SIZE, status=status,
                    supplier_key=supplier_key, suppliers=suppliers)


async def _form_data(db) -> dict:
    variants, _ = await catalog.list_inventory_variants(db, limit=None)
    return dict(suppliers=await repository.active_suppliers(db), variants=variants)


# UC-33 Lập phiếu nhập — Dữ liệu form tạo/sửa (specs/use-cases/inventory/UC-33-create-goods-receipt.md)
async def receipt_form_data() -> dict:
    async with _database() as db:
        return await _form_data(db)


# UC-33 Lập phiếu nhập — Xem chi tiết phiếu (specs/use-cases/inventory/UC-33-create-goods-receipt.md)
async def get_receipt(receipt_key: UUID) -> dict:
    async with _database() as db:
        receipt = await _receipt(db, receipt_key)
        supplier = await _supplier(db, receipt["goods_receipt_supplier_key"])
        receipt["supplier_name"] = supplier["supplier_name"]
        lines = await repository.receipt_lines(db, receipt_key)
        metadata = {row["variant_key"]: row for row in await catalog.get_inventory_variants(
            db, [line["goods_receipt_detail_variant_key"] for line in lines])}
        lines = [line | metadata.get(line["goods_receipt_detail_variant_key"], {}) for line in lines]
        return dict(receipt=receipt, lines=lines, **(await _form_data(db)))


# UC-33 Lập phiếu nhập — Tạo hoặc cập nhật phiếu nháp (specs/use-cases/inventory/UC-33-create-goods-receipt.md)
async def save_receipt(data: ReceiptInput, account_key: UUID, *, receipt_key: UUID | None = None) -> dict:
    async with _database() as db:
        if receipt_key is not None:
            _draft(await _receipt(db, receipt_key, lock=True))
        supplier = await _supplier(db, data.supplier_key, lock=True)
        if supplier["supplier_status"] != "ACTIVE":
            raise InventoryError("Nhà cung cấp đã ngừng hợp tác", status_code=409,
                                 field_errors={"supplier_key": "Chọn nhà cung cấp đang hợp tác"})
        keys = [line.variant_key for line in data.lines]
        variants = await catalog.get_inventory_variants(db, keys, lock=True)
        if {row["variant_key"] for row in variants} != set(keys):
            raise InventoryError("Không tìm thấy biến thể", status_code=404,
                                 field_errors={"lines": "Một hoặc nhiều biến thể không tồn tại"})
        if receipt_key is None:
            receipt = await repository.create_receipt(db, supplier_key=data.supplier_key,
                                                       account_key=account_key, total=data.total_price)
            receipt_key = receipt["goods_receipt_key"]
        else:
            await repository.update_receipt(db, receipt_key, supplier_key=data.supplier_key, total=data.total_price)
        await repository.replace_receipt_lines(db, receipt_key, [line.model_dump() | {"total_price": line.total_price}
                                                                 for line in data.lines])
        return await _receipt(db, receipt_key)


# UC-33 Lập phiếu nhập — Hủy phiếu nháp (specs/use-cases/inventory/UC-33-create-goods-receipt.md)
async def cancel_receipt(receipt_key: UUID) -> None:
    async with _database() as db:
        _draft(await _receipt(db, receipt_key, lock=True))
        await repository.set_receipt_status(db, receipt_key, "CANCELLED")


# UC-34 Xác nhận phiếu nhập — Khóa phiếu, sản phẩm và biến thể để cộng tồn và tính giá vốn (specs/use-cases/inventory/UC-34-confirm-goods-receipt.md)
async def confirm_receipt(receipt_key: UUID) -> None:
    async with _database() as db:
        receipt = await _receipt(db, receipt_key, lock=True)
        _draft(receipt)
        stored = await repository.receipt_lines(db, receipt_key)
        try:
            data = ReceiptInput(supplier_key=receipt["goods_receipt_supplier_key"], lines=[
                dict(variant_key=line["goods_receipt_detail_variant_key"],
                     quantity=line["goods_receipt_detail_quantity"], unit_price=int(line["goods_receipt_detail_unit_price"]))
                for line in stored])
        except ValidationError as exc:
            raise InventoryError("Chi tiết phiếu nhập không hợp lệ", status_code=503) from exc
        if data.total_price != receipt["goods_receipt_final_price"]:
            raise InventoryError("Tổng tiền phiếu không khớp chi tiết", status_code=503)
        keys = [line.variant_key for line in data.lines]
        stocks = await catalog.lock_stock(db, keys, mode="update")
        if set(stocks) != set(keys):
            raise InventoryError("Không tìm thấy biến thể", status_code=404)
        for line in sorted(data.lines, key=lambda item: item.variant_key):
            stock = stocks[line.variant_key]
            quantity = stock["quantity"] + line.quantity
            if quantity > MAX_QUANTITY:
                raise InventoryError("Số lượng tồn vượt giới hạn lưu trữ", status_code=409)
            value = Decimal(stock["quantity"]) * stock["cost_price"] + Decimal(line.total_price)
            cost = int((value / Decimal(quantity)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            await catalog.set_stock(db, line.variant_key, quantity=quantity, cost_price=cost)
        await repository.set_receipt_status(db, receipt_key, "CONFIRMED")
    # Cache failure cannot undo a committed receipt or ask staff to confirm it again.
    try:
        await catalog.bump_catalog_version()
    except Exception:
        logger.warning("Catalog cache invalidation failed after confirming receipt %s", receipt["goods_receipt_id"])


# UC-39 Xem tồn kho — Đọc số lượng hiện tại và đánh dấu tồn kho thấp (specs/use-cases/inventory/UC-39-view-stock.md)
async def list_stock(
    *, q: str = "", category_key: UUID | None = None, page: int = 1, sort: str = "name_asc", low_stock: bool = False,
) -> dict:
    offset = _page(page)
    async with _database() as db:
        categories = await catalog.inventory_categories(db)
        if category_key is not None and category_key not in {row["category_key"] for row in categories}:
            raise InventoryError("Danh mục không hợp lệ")
        variants, total = await catalog.list_inventory_variants(db, q=q, category_key=category_key,
                                                               offset=offset, limit=PAGE_SIZE, sort=sort,
                                                               max_quantity=LOW_STOCK_THRESHOLD if low_stock else None)
        rows = [
            variant | {"is_low_stock": variant["quantity"] <= LOW_STOCK_THRESHOLD}
            for variant in variants
        ]
        return dict(stocks=rows, total=total, page=page, page_size=PAGE_SIZE, q=q.strip(),
                    category_key=category_key, categories=categories, sort=sort, low_stock=low_stock)


async def has_confirmed_receipt(db, variant_keys: list[UUID]) -> bool:
    """Catalog giữ khóa sản phẩm; đọc phiếu không khóa để tránh đảo thứ tự khóa."""
    return await repository.has_confirmed_receipt(db, variant_keys)


# UC-35 Tự cộng lại tồn kho khi giao không thành công — Nhận biết tồn chuyển từ 0 lên dương (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def restore_failed_delivery_stock(db, variant_lines) -> bool:
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    stock_restored = False
    for variant_key, quantity in sorted(variant_lines):
        if await catalog.restore_stock(db, variant_key, quantity):
            stock_restored = True
    return stock_restored


# UC-37 Xem dashboard — Tổng tiền nhập trong kỳ báo cáo (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_purchase_totals(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> list[PurchaseTotal]:
    return await repository.get_purchase_totals(db, starts_at, ends_before)
