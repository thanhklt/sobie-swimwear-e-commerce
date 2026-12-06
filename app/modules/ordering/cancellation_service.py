"""Quyền, trạng thái và transaction hủy đơn của UC-22."""

from datetime import UTC, datetime
import logging
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.inventory import facade as inventory_facade
from app.modules.ordering import cancellation_repository as repository
from app.modules.ordering.schemas import EmployeeCancellation
from app.modules.ordering.service import ORDER_STATUS_LABELS
from app.modules.promotion import service as promotion_service


logger = logging.getLogger(__name__)
_EMPLOYEE_CANCELLABLE = frozenset({"PENDING", "CONFIRMED", "AWAITING_PICKUP"})
_PAGE_SIZE = 25
_LOCAL_TIME = ZoneInfo("Asia/Ho_Chi_Minh")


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
            raise CancellationReasonError("Vui lòng nhập lý do hủy từ 1 đến 500 ký tự.") from exc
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
                await promotion_service.refund_promotion(db, promotion_key)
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


async def list_employee_orders(session_factory, page: int) -> dict:
    async with session_factory() as db:
        total = await repository.count_employee_orders(db)
        pages = max(1, (total + _PAGE_SIZE - 1) // _PAGE_SIZE)
        page = min(page, pages)
        orders = await repository.list_employee_orders(db, offset=(page - 1) * _PAGE_SIZE, limit=_PAGE_SIZE)
        return {
            "orders": [
                {
                    "code": order.order_code,
                    "recipient": order.order_customer_name,
                    "status": ORDER_STATUS_LABELS[order.order_status],
                    "total": order.order_total_price,
                    "date": order.order_created_date.astimezone(_LOCAL_TIME).strftime("%d/%m/%Y %H:%M"),
                }
                for order in orders
            ],
            "page": page,
            "pages": pages,
        }


async def get_employee_order(session_factory, code: str) -> dict | None:
    async with session_factory() as db:
        record = await repository.find_employee_order(db, code)
        if record is None:
            return None
        order, payment = record
        return {
            "code": order.order_code,
            "status": ORDER_STATUS_LABELS[order.order_status],
            "total": order.order_total_price,
            "recipient": order.order_customer_name,
            "phone": order.order_customer_phone_number,
            "address": ", ".join((
                order.order_customer_house_number, order.order_customer_ward, order.order_customer_city,
            )),
            "payment": payment,
            "paid": order.order_payment_status == "PAID",
            "can_cancel": order.order_status in _EMPLOYEE_CANCELLABLE,
            "delivered": order.order_status == "DELIVERED",
            "cancellation_reason": (
                await repository.find_cancellation_reason(db, order.order_key)
                if order.order_status == "CANCELLED" else None
            ),
        }
