"""Quản lý nhà cung cấp (UC-32)."""

from uuid import UUID

from app.modules.inventory.errors import InventoryError
from app.modules.inventory.repository import goods_receipts as receipt_repository
from app.modules.inventory.repository import suppliers as supplier_repository
from app.modules.inventory.schemas import SupplierInput
from app.modules.inventory.services._database import _PAGE_SIZE, _database, _page


async def _supplier(db, supplier_key: UUID, *, lock: bool = False) -> dict:
    read = supplier_repository.read_a_supplier_for_update if lock else supplier_repository.read_a_supplier
    row = await read(db, supplier_key)
    if row is None:
        raise InventoryError("Không tìm thấy nhà cung cấp", status_code=404)
    return row


async def list_suppliers(session_factory, *, q: str = "", page: int = 1) -> dict:
    offset = _page(page)
    async with _database(session_factory) as db:
        suppliers, total = await supplier_repository.read_suppliers(db, q=q, offset=offset, limit=_PAGE_SIZE)
        return dict(suppliers=suppliers, total=total, page=page, page_size=_PAGE_SIZE, q=q.strip())


async def get_supplier(session_factory, supplier_key: UUID) -> dict:
    async with _database(session_factory) as db:
        return await _supplier(db, supplier_key)


async def save_supplier(session_factory, data: SupplierInput, *, supplier_key: UUID | None = None) -> dict:
    async with _database(session_factory) as db:
        if supplier_key is None:
            return await supplier_repository.create_a_supplier(db, **data.model_dump())
        await _supplier(db, supplier_key, lock=True)
        return await supplier_repository.update_a_supplier(db, supplier_key, **data.model_dump())


async def deactivate_supplier(session_factory, supplier_key: UUID) -> None:
    async with _database(session_factory) as db:
        supplier = await _supplier(db, supplier_key, lock=True)
        if supplier["supplier_status"] != "ACTIVE":
            raise InventoryError("Nhà cung cấp đã ngừng hợp tác", status_code=409)
        await supplier_repository.update_a_supplier_to_inactive(db, supplier_key)


async def delete_supplier(session_factory, supplier_key: UUID) -> None:
    async with _database(session_factory) as db:
        await _supplier(db, supplier_key, lock=True)
        if await receipt_repository.read_a_goods_receipt_exists_for_supplier(db, supplier_key):
            raise InventoryError("Nhà cung cấp đã có phiếu nhập; hãy chọn Ngừng hợp tác", status_code=409)
        await supplier_repository.delete_a_supplier(db, supplier_key)
