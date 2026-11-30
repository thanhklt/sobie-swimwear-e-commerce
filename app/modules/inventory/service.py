"""Tầng Service của module inventory: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Đọc tồn kho theo biến thể (cho catalog, shopping, reporting).
- Trừ / cộng tồn trong transaction của bên gọi (cho ordering).
- Đọc giá vốn hiện tại (cho ordering, reporting).
- Tạo dòng tồn kho khi tạo biến thể (cho catalog).
- Đọc tồn kho thấp và tiền nhập theo nhà cung cấp (cho reporting).

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.inventory import repository
from app.modules.inventory.schemas import PurchaseTotal

LOW_STOCK_THRESHOLD = 5
logger = logging.getLogger(__name__)


# UC-34 — Main Flow 2–7, AC-1–AC-4: cập nhật giá vốn khi phiếu nhập được xác nhận.
async def confirm_goods_receipt(
    db: AsyncSession, receipt_key: UUID, *, cache: catalog.CatalogVersionCache | None = None
) -> None:
    async with transaction(db):
        receipt = await repository.lock_goods_receipt(db, receipt_key)
        if receipt is None or receipt.goods_receipt_status != "DRAFT":
            raise ValueError("Chỉ xác nhận được phiếu nhập ở trạng thái Nháp.")

        details = await repository.get_receipt_details(db, receipt_key)
        if not details:
            raise ValueError("Phiếu nhập phải có ít nhất một dòng hàng.")
        variants = {line.goods_receipt_detail_variant_key for line in details}
        await catalog.lock_products_and_variants(db, variants)
        stock_by_variant = await repository.lock_stock_rows(db, variants)
        if stock_by_variant.keys() != variants:
            raise ValueError("Thiếu bản ghi tồn kho cho biến thể trong phiếu nhập.")

        for line in details:
            stock = stock_by_variant[line.goods_receipt_detail_variant_key]
            quantity = line.goods_receipt_detail_quantity
            new_quantity = stock.stock_quantity + quantity
            value = stock.stock_quantity * stock.stock_cost_price
            value += quantity * line.goods_receipt_detail_unit_price
            stock.stock_cost_price = (value / new_quantity).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
            stock.stock_quantity = new_quantity
        receipt.goods_receipt_status = "CONFIRMED"

    if cache is not None:
        try:
            await catalog.bump_catalog_version(cache)
        except Exception:
            logger.warning(
                "Không thể tăng catalog_version sau khi xác nhận phiếu %s",
                receipt_key,
                exc_info=True,
            )


# UC-19/20 — Trừ tồn và trả đơn giá vốn dưới cùng khóa dòng dùng khi nhập hàng.
async def decrease_stock(db: AsyncSession, quantities: dict[UUID, int]) -> dict[UUID, int]:
    """Trả giá vốn của từng SKU. Bên gọi giữ transaction đến khi lưu xong đơn."""
    if not db.in_transaction():
        raise RuntimeError("Trừ tồn kho cần transaction của bên gọi.")
    if any(quantity <= 0 for quantity in quantities.values()):
        raise ValueError("Số lượng đặt mua phải lớn hơn 0.")
    stock_by_variant = await repository.lock_stock_rows(db, set(quantities))
    for variant_key, quantity in quantities.items():
        stock = stock_by_variant.get(variant_key)
        if stock is None or stock.stock_quantity < quantity:
            raise ValueError(f"Không đủ tồn kho cho biến thể {variant_key}.")

    costs = {}
    for variant_key, quantity in quantities.items():
        stock = stock_by_variant[variant_key]
        stock.stock_quantity -= quantity
        costs[variant_key] = int(stock.stock_cost_price)
    return costs


# UC-37 Xem dashboard — Main Flow 3.5, AC-4 và AC-6
# specs/use-cases/reporting/UC-37-view-dashboard.md
async def get_stock(
    db: AsyncSession, variant_keys: Iterable[UUID] | None = None
) -> dict[UUID, int]:
    """Đọc tồn kho theo biến thể cho catalog, hoặc danh sách tồn thấp cho reporting."""
    if variant_keys is not None:
        return await repository.find_stock_quantities(db, list(variant_keys))
    return await repository.get_stock(db, LOW_STOCK_THRESHOLD)


async def get_purchase_totals(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> list[PurchaseTotal]:
    return await repository.get_purchase_totals(db, starts_at, ends_before)


async def get_stock_for_cart_merge(db, variant_keys):
    return await repository.lock_stock_quantities(db, variant_keys)


async def lock_stock_for_order(db, variant_keys):
    """Khóa tồn kho để kiểm tra và trừ tồn trong transaction tạo đơn."""
    return await repository.lock_stock_for_update(db, variant_keys)


async def restore_failed_delivery_stock(db, variant_lines):
    """Cộng lại từng dòng hàng; caller giữ transaction cùng cập nhật đơn."""
    for variant_key, quantity in variant_lines:
        await repository.restore_variant_stock(db, variant_key, quantity)


async def deduct_stock(db, variant_key, quantity: int) -> None:
    """Trừ tồn trong transaction của caller (ordering đặt hàng)."""
    await repository.deduct_variant_stock(db, variant_key, quantity)


async def get_cost_price(db, variant_key):
    return await repository.cost_price_for_variant(db, variant_key)
