"""Lập và xác nhận phiếu nhập (UC-33/34), tra cứu phiếu cho Catalog và Reporting."""

import logging
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from pydantic import ValidationError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.catalog import facade as catalog
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.repository import goods_receipts as receipt_repository
from app.modules.inventory.repository import suppliers as supplier_repository
from app.modules.inventory.schemas import PurchaseTotal, ReceiptInput, ReceiptStatus
from app.modules.inventory.services._database import _PAGE_SIZE, _database, _page
from app.modules.inventory.services.suppliers import _supplier


logger = logging.getLogger(__name__)
MAX_QUANTITY = 2_147_483_647


async def _receipt(db, receipt_key: UUID, *, lock: bool = False) -> dict:
    read = receipt_repository.read_a_goods_receipt_for_update if lock else receipt_repository.read_a_goods_receipt
    row = await read(db, receipt_key)
    if row is None:
        raise InventoryError("Không tìm thấy phiếu nhập", status_code=404)
    return row


def _draft(receipt: dict) -> None:
    if receipt["goods_receipt_status"] != "DRAFT":
        raise InventoryError("Phiếu không còn ở trạng thái Nháp", status_code=409)


async def list_receipts(session_factory, *, status: str | None = None, supplier_key: UUID | None = None, page: int = 1) -> dict:
    offset = _page(page)
    if status is not None and status not in {item.value for item in ReceiptStatus}:
        raise InventoryError("Trạng thái phiếu nhập không hợp lệ")
    async with _database(session_factory) as db:
        if supplier_key is not None:
            await _supplier(db, supplier_key)
        rows, total = await receipt_repository.read_goods_receipts(
            db, status=status, supplier_key=supplier_key, offset=offset, limit=_PAGE_SIZE,
        )
        suppliers, _ = await supplier_repository.read_suppliers(db, limit=None)
        return dict(receipts=rows, total=total, page=page, page_size=_PAGE_SIZE, status=status,
                    supplier_key=supplier_key, suppliers=suppliers)


async def _form_data(db) -> dict:
    variants, _ = await catalog.list_inventory_variants(db, limit=None)
    return dict(suppliers=await supplier_repository.read_suppliers_active(db), variants=variants)


async def receipt_form_data(session_factory) -> dict:
    async with _database(session_factory) as db:
        return await _form_data(db)


async def get_receipt(session_factory, receipt_key: UUID) -> dict:
    async with _database(session_factory) as db:
        receipt = await _receipt(db, receipt_key)
        supplier = await _supplier(db, receipt["goods_receipt_supplier_key"])
        receipt["supplier_name"] = supplier["supplier_name"]
        lines = await receipt_repository.read_goods_receipt_details(db, receipt_key)
        metadata = {row["variant_key"]: row for row in await catalog.get_inventory_variants(
            db, [line["goods_receipt_detail_variant_key"] for line in lines])}
        lines = [line | metadata.get(line["goods_receipt_detail_variant_key"], {}) for line in lines]
        return dict(receipt=receipt, lines=lines, **(await _form_data(db)))


async def save_receipt(session_factory, data: ReceiptInput, account_key: UUID, *, receipt_key: UUID | None = None) -> dict:
    async with _database(session_factory) as db:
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
            receipt = await receipt_repository.create_a_goods_receipt(
                db, supplier_key=data.supplier_key, account_key=account_key, total=data.total_price,
            )
            receipt_key = receipt["goods_receipt_key"]
        else:
            await receipt_repository.update_a_goods_receipt(
                db, receipt_key, supplier_key=data.supplier_key, total=data.total_price,
            )
        await receipt_repository.update_goods_receipt_details_for_receipt(
            db, receipt_key, [line.model_dump() | {"total_price": line.total_price} for line in data.lines],
        )
        return await _receipt(db, receipt_key)


async def cancel_receipt(session_factory, receipt_key: UUID) -> None:
    async with _database(session_factory) as db:
        _draft(await _receipt(db, receipt_key, lock=True))
        await receipt_repository.update_a_goods_receipt_to_cancelled(db, receipt_key)


# UC-34 Xác nhận phiếu nhập — Khóa phiếu, sản phẩm và biến thể để cộng tồn và tính giá vốn (specs/use-cases/inventory/UC-34-confirm-goods-receipt.md)
async def confirm_receipt(session_factory, receipt_key: UUID) -> None:
    async with _database(session_factory) as db:
        receipt = await _receipt(db, receipt_key, lock=True)
        _draft(receipt)
        stored = await receipt_repository.read_goods_receipt_details(db, receipt_key)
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
        await receipt_repository.update_a_goods_receipt_to_confirmed(db, receipt_key)
    # Cache failure cannot undo a committed receipt or ask staff to confirm it again.
    try:
        await catalog.bump_catalog_version()
    except Exception:
        logger.warning("Catalog cache invalidation failed after confirming receipt %s", receipt["goods_receipt_id"])


async def has_confirmed_receipt(db, variant_keys: list[UUID]) -> bool:
    """Catalog giữ khóa sản phẩm; đọc phiếu không khóa để tránh đảo thứ tự khóa."""
    return await receipt_repository.read_a_goods_receipt_detail_exists_for_confirmed_receipts(db, variant_keys)


async def get_purchase_totals(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> list[PurchaseTotal]:
    return await receipt_repository.read_goods_receipt_totals_by_supplier(db, starts_at, ends_before)
