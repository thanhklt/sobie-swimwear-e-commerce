"""UC-30 AC-12: thứ tự voucher trên trang chủ (đặt từng voucher, lưu hàng loạt);
UC-09: chọn voucher hiển thị trên trang chủ (catalog gọi qua facade)."""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from typing import Any, Iterable

from pydantic import ValidationError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.promotion import errors, schemas
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services._common import _home_order_no, _voucher_is_eligible_for_home


def _home_order_version(orders: Iterable[tuple[str, int]]) -> str:
    payload = json.dumps(sorted(orders), separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def voucher_home_order_version(rows: Iterable[dict[str, Any]]) -> str:
    return _home_order_version(
        (row["promotion_id"], row["home_order_no"])
        for row in rows
        if row["promotion_type"] == "CODE" and row["home_order_no"] is not None
    )


# UC-30 Quản lý voucher — Đặt hoặc gỡ thứ tự trên trang chủ (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def set_voucher_home_order(session_factory, promotion_id: str, value: str) -> None:
    async with session_factory() as db:
        home_order_no = _home_order_no(value)
        async with transaction(db):
            await promotion_repository.create_a_promotion_lock(db)
            if not await promotion_repository.update_a_promotion_home_order_no(db, promotion_id.strip().upper(), home_order_no):
                raise errors.PromotionValidationError("home_order_no", "Không tìm thấy voucher.")
        await catalog.invalidate_home_vouchers()


async def reorder_home_vouchers(session_factory, raw_promotion_ids: list[str], expected_version: str) -> None:
    """Cập nhật hàng loạt thứ tự hiển thị voucher trên trang chủ (1..N) và xóa cache."""
    async with session_factory() as db:
        try:
            batch = schemas.HomeVoucherOrderBatch(promotion_ids=raw_promotion_ids)
        except ValidationError as exc:
            msg = exc.errors()[0].get("msg", "Danh sách thứ tự trang chủ không hợp lệ.") if exc.errors() else "Danh sách thứ tự trang chủ không hợp lệ."
            raise errors.PromotionValidationError("home_order_no", msg.replace("Value error, ", "")) from None

        for pid in batch.promotion_ids:
            if len(pid) > 10 or not pid.startswith("KM-") or not pid[3:].isdigit() or len(pid[3:]) != 4:
                raise errors.PromotionValidationError("home_order_no", "Mã voucher cập nhật thứ tự không hợp lệ.")

        async with transaction(db):
            await promotion_repository.create_a_promotion_lock(db)
            current_orders = await promotion_repository.read_promotion_home_orders(db)
            if expected_version != _home_order_version(current_orders):
                raise errors.PromotionValidationError(
                    "home_order_version",
                    "Thứ tự voucher đã thay đổi. Vui lòng tải lại danh sách trước khi lưu.",
                )
            ok = await promotion_repository.update_promotions_home_order_no(db, batch.promotion_ids)
            if not ok:
                raise errors.PromotionValidationError(
                    "home_order_no",
                    "Chỉ có thể đặt thứ tự hiển thị trang chủ cho các voucher tồn tại trong hệ thống.",
                )
        await catalog.invalidate_home_vouchers()


# UC-09 Xem trang chủ — Chọn voucher được hiển thị (specs/use-cases/catalog/UC-09-view-home-page.md)
async def home_vouchers(db, now: datetime):
    vouchers = []
    boundaries = []
    for code, percent, threshold, start, end, enabled, has_uses in await promotion_repository.read_code_promotions_for_home(db, now):
        boundaries.append(end)
        if start is not None and start > now:
            boundaries.append(start)
        if _voucher_is_eligible_for_home(now, start, end, enabled=enabled, has_uses=has_uses):
            vouchers.append((code, percent, threshold))
    return vouchers, min(boundaries, default=None)
