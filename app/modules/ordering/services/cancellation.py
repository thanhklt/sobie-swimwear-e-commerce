"""UC-22 hủy đơn (khách và Nhân viên): quyền, trạng thái và transaction hủy đơn."""

from datetime import UTC, datetime
import logging

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.inventory import facade as inventory_facade
from app.modules.ordering import errors
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.schemas import EmployeeCancellation
from app.modules.promotion import facade as promotion_facade
from app.modules.shipping import facade as shipping_facade


logger = logging.getLogger(__name__)
_EMPLOYEE_CANCELLABLE = frozenset({"PENDING", "CONFIRMED", "AWAITING_PICKUP"})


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
            raise errors.CancellationReasonError(message) from exc
        statuses = _EMPLOYEE_CANCELLABLE
        source = "EMPLOYEE"
        owner = None
    elif actor.role == Role.CUSTOMER:
        statuses = {"PENDING"}
        source = "CUSTOMER"
        owner = actor.account_key
        note = None
    else:
        raise errors.CancellationError(errors.CUSTOMER_CANCELLATION_MESSAGES["forbidden"], code="forbidden")

    campaign_refunded = False
    try:
        async with session_factory() as db, transaction(db):
            order = await order_repository.read_a_order_for_update(db, code, account_key=owner)
            if order is None:
                raise errors.OrderNotFound("Không tìm thấy đơn hàng.")
            old_status = order.order_status
            if old_status not in statuses:
                error_code = f"status_{old_status.lower()}"
                raise errors.CancellationError(errors.CUSTOMER_CANCELLATION_MESSAGES[error_code], code=error_code)
            lines = await order_repository.read_order_details_for_stock(db, order.order_key)
            stock_restored = await inventory_facade.restore_failed_delivery_stock(db, lines)
            promotion_key = order.order_code_promotion_key or order.order_order_promotion_key
            if promotion_key is not None:
                await promotion_facade.refund_promotion(db, promotion_key)
            promo_lines = await order_repository.read_order_details_for_promotion_refund(db, order.order_key)
            campaign_refunded = await promotion_facade.refund_campaign_budgets(
                db,
                order_promotion_key=promotion_key,
                order_discount_amount=int(getattr(order, "order_discount_amount", 0) or 0),
                product_lines=promo_lines,
            )
            order.order_status = "CANCELLED"
            order.order_updated_date = datetime.now(UTC)
            order_repository.create_a_order_status_history_for_cancellation(
                db, order_key=order.order_key, old_status=old_status,
                actor_key=actor.account_key, source=source, reason=note,
            )
            if old_status == "AWAITING_PICKUP":
                await shipping_facade.notify_order_cancelled(code)
    except (errors.OrderNotFound, errors.CancellationError):
        raise
    except (SQLAlchemyError, ValueError, shipping_facade.ShippingCarrierError) as exc:
        logger.warning("Hủy đơn %s thất bại (%s)", code, type(exc).__name__)
        raise errors.CancellationError(errors.CUSTOMER_CANCELLATION_MESSAGES["failed"]) from exc

    if stock_restored or campaign_refunded:
        await catalog_facade.invalidate_product_list()
    if promotion_key is not None or campaign_refunded:
        await catalog_facade.invalidate_home_vouchers()
