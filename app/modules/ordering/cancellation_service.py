"""Quyền, trạng thái và transaction hủy đơn của UC-22."""

from datetime import UTC, datetime
import logging

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.inventory import facade as inventory_facade
from app.modules.ordering import cancellation_repository as repository
from app.modules.ordering.schemas import EmployeeCancellation
from app.modules.ordering.service import ORDER_STATUS_LABELS
from app.modules.promotion import facade as promotion_facade


logger = logging.getLogger(__name__)
_EMPLOYEE_CANCELLABLE = frozenset({"PENDING", "CONFIRMED", "AWAITING_PICKUP"})


class OrderNotFound(LookupError):
    pass


class CancellationError(ValueError):
    def __init__(self, message: str, *, code: str = "failed"):
        super().__init__(message)
        self.code = code


CUSTOMER_CANCELLATION_MESSAGES = {
    "forbidden": "Tài khoản của bạn không có quyền hủy đơn.",
    "failed": "Hủy đơn không thành công. Vui lòng thử lại.",
    **{
        f"status_{status.lower()}": f"Đơn đang ở trạng thái {label}. Không thể hủy đơn."
        for status, label in ORDER_STATUS_LABELS.items() if status != "PENDING"
    },
}


class CancellationReasonError(CancellationError):
    pass


# UC-22 Hủy đơn hàng — Hoàn tồn và cập nhật đơn trong cùng transaction (specs/use-cases/ordering/UC-22-cancel-order.md)
async def cancel_order(session_factory, code: str, *, actor: AuthenticatedSession, reason: str = "") -> None:
    """Hoàn tồn, lượt ưu đãi và ghi lịch sử cùng transaction đổi trạng thái."""
    if actor.role == Role.EMPLOYEE:
        try:
            note = EmployeeCancellation(reason=reason).reason
        except ValidationError as exc:
            text = (reason or "").strip()
            if not text:
                message = "Vui lòng nhập lý do hủy."
            elif len(text) > 500:
                message = "Lý do hủy tối đa 500 ký tự."
            else:
                message = "Lý do hủy không hợp lệ."
            raise CancellationReasonError(message) from exc
        statuses = _EMPLOYEE_CANCELLABLE
        source = "EMPLOYEE"
        owner = None
    elif actor.role == Role.CUSTOMER:
        statuses = {"PENDING"}
        source = "CUSTOMER"
        owner = actor.account_key
        note = None
    else:
        raise CancellationError(CUSTOMER_CANCELLATION_MESSAGES["forbidden"], code="forbidden")

    try:
        async with session_factory() as db, transaction(db):
            order = await repository.lock_order(db, code, account_key=owner)
            if order is None:
                raise OrderNotFound("Không tìm thấy đơn hàng.")
            old_status = order.order_status
            if old_status not in statuses:
                error_code = f"status_{old_status.lower()}"
                raise CancellationError(CUSTOMER_CANCELLATION_MESSAGES[error_code], code=error_code)
            lines = await repository.order_stock_lines(db, order.order_key)
            stock_restored = await inventory_facade.restore_failed_delivery_stock(db, lines)
            promotion_key = order.order_code_promotion_key or order.order_order_promotion_key
            if promotion_key is not None:
                await promotion_facade.refund_promotion(db, promotion_key)
            order.order_status = "CANCELLED"
            order.order_updated_date = datetime.now(UTC)
            repository.record_cancellation(
                db, order_key=order.order_key, old_status=old_status,
                actor_key=actor.account_key, source=source, reason=note,
            )
    except (OrderNotFound, CancellationError):
        raise
    except (SQLAlchemyError, ValueError) as exc:
        logger.warning("Hủy đơn %s thất bại (%s)", code, type(exc).__name__)
        raise CancellationError(CUSTOMER_CANCELLATION_MESSAGES["failed"]) from exc

    if stock_restored:
        await catalog_facade.invalidate_product_list()
    if promotion_key is not None:
        await catalog_facade.invalidate_home_vouchers()
