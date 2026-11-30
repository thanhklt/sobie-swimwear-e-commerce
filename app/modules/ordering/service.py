"""Service ordering — nghiệp vụ đặt hàng / vòng đời / hóa đơn."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from app.modules.ordering import repository
from app.modules.ordering.dependencies import (
    AppliedPromotion,
    CatalogPricing,
    InventoryGateway,
    NoPromotionGateway,
    PromotionGateway,
)
from app.modules.ordering.exceptions import (
    CancelNotAllowedError,
    EmptyCartError,
    InsufficientStockError,
    InvalidCancelReasonError,
    InvalidOrderStateError,
    MissingShippingInfoError,
    OrderNotFoundError,
    PriceChangedError,
    UnpaidQrConfirmError,
)
from app.modules.ordering.models import Order, OrderDetail
from app.modules.ordering.schemas import (
    InvoiceView,
    OrderLineQuote,
    OrderLineView,
    OrderQuote,
    OrderView,
    ShippingInfo,
    StatusHistoryView,
)
from app.modules.shopping import service as shopping_service
from app.config.settings import Config
from app.database.transaction import transaction
from app.utils import line_amount, to_vnd

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_QR_PAYMENT_HOURS = 24

_CUSTOMER_CANCEL_STATUSES = frozenset({"PENDING"})
_EMPLOYEE_CANCEL_STATUSES = frozenset({"PENDING", "CONFIRMED", "AWAITING_PICKUP"})

# Nhãn tiếng Việt theo UC / data model (PENDING = Chưa xử lý, …)
_STATUS_LABELS: dict[str, str] = {
    "PENDING": "Chưa xử lý",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Giao thành công",
    "DELIVERY_FAILED": "Giao không thành công",
    "CANCELLED": "Đã hủy",
}

# Tab UI list đơn (ảnh tham chiếu) → order_status codes
STATUS_TABS: dict[str, list[str] | None] = {
    "all": None,
    "pending": ["PENDING"],
    "processing": ["CONFIRMED", "AWAITING_PICKUP"],
    "shipping": ["SHIPPING"],
    "delivered": ["DELIVERED"],
    "cancelled": ["CANCELLED"],
}

STATUS_TAB_LABELS: dict[str, str] = {
    "all": "Tất cả",
    "pending": "Chờ xác nhận",
    "processing": "Đang xử lý",
    "shipping": "Đang giao",
    "delivered": "Đã giao",
    "cancelled": "Đã hủy",
}

# Nhãn badge trên list (gần ảnh tham chiếu)
LIST_STATUS_LABELS: dict[str, str] = {
    "PENDING": "Chờ xác nhận",
    "CONFIRMED": "Đang xử lý",
    "AWAITING_PICKUP": "Đang xử lý",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

PERIOD_OPTIONS: dict[str, int | None] = {
    "all": None,
    "30": 30,
    "90": 90,
    "365": 365,
}


async def preview_checkout(session_factory, account_key):
    """API checkout (main): đọc các dòng giỏ để xem trước đơn."""
    async with session_factory() as db:
        return await shopping_service.get_checkout_items(db, account_key)


def _status_label(code: str | None) -> str:
    if not code:
        return ""
    return _STATUS_LABELS.get(code, code)


def _history_event_label(*, to_status: str) -> str:
    """Mốc timeline: chỉ nhãn trạng thái mới (PENDING→Chưa xử lý, CONFIRMED→Đã xác nhận…)."""
    return _status_label(to_status)


def _shipping_fee() -> Decimal:
    return to_vnd(Decimal(str(Config.SHIPPING_FEE)))


def _new_order_code() -> str:
    return "".join(secrets.choice(_CROCKFORD) for _ in range(8))


def _validate_shipping(info: ShippingInfo) -> None:
    checks = {
        "name": info.name,
        "phone": info.phone,
        "house_number": info.house_number,
        "ward": info.ward,
        "city": info.city,
        "country": info.country,
    }
    for field, value in checks.items():
        if not value or not str(value).strip():
            raise MissingShippingInfoError(field)


async def _unique_order_code(db: AsyncSession) -> str:
    for _ in range(20):
        code = _new_order_code()
        if not await repository.order_code_exists(db, code):
            return code
    raise RuntimeError("Không sinh được order_code duy nhất")


async def build_quote(
    db: AsyncSession,
    *,
    account_key: UUID,
    inventory: InventoryGateway,
    pricing: CatalogPricing,
    promotion: PromotionGateway | None = None,
    voucher_code: str | None = None,
) -> OrderQuote:
    """Tính tạm tính / giảm / phí / tổng từ giỏ hiện tại (không ghi DB)."""
    promo = promotion or NoPromotionGateway()
    cart = await shopping_service.list_cart_variant_quantities(db, account_key)
    lines: list[OrderLineQuote] = []
    for variant_key, quantity in cart.items():
        stock = await inventory.get_stock_quantity(variant_key)
        if stock <= 0:
            continue
        if quantity > stock:
            raise InsufficientStockError(str(variant_key))
        unit = to_vnd(await pricing.get_unit_price(variant_key))
        cost = to_vnd(await inventory.get_cost_price(variant_key))
        lines.append(
            OrderLineQuote(
                variant_key=variant_key,
                quantity=quantity,
                unit_price=unit,
                line_total=line_amount(unit, quantity),
                cost_price=cost,
            )
        )
    if not lines:
        raise EmptyCartError()

    subtotal = to_vnd(sum((ln.line_total for ln in lines), Decimal("0")))
    applied = await promo.quote(subtotal=subtotal, voucher_code=voucher_code)
    discount = to_vnd(applied.discount_amount)
    if discount > subtotal:
        discount = subtotal
    shipping = _shipping_fee()
    total = to_vnd(subtotal - discount + shipping)
    return OrderQuote(
        lines=tuple(lines),
        subtotal=subtotal,
        discount_amount=discount,
        shipping_fee=shipping,
        total_price=total,
        order_promotion_key=applied.order_promotion_key,
        code_promotion_key=applied.code_promotion_key,
    )


async def _place_order(
    db: AsyncSession,
    *,
    account_key: UUID,
    payment_name: str,
    shipping: ShippingInfo,
    inventory: InventoryGateway,
    pricing: CatalogPricing,
    promotion: PromotionGateway | None = None,
    voucher_code: str | None = None,
    expected_total: Decimal | None = None,
) -> Order:
    _validate_shipping(shipping)
    promo = promotion or NoPromotionGateway()

    async with transaction(db):
        quote = await build_quote(
            db,
            account_key=account_key,
            inventory=inventory,
            pricing=pricing,
            promotion=promo,
            voucher_code=voucher_code,
        )
        if expected_total is not None and to_vnd(expected_total) != quote.total_price:
            raise PriceChangedError(quote.total_price)

        for line in quote.lines:
            try:
                await inventory.deduct_stock(line.variant_key, line.quantity)
            except InsufficientStockError:
                raise
            except Exception as exc:
                raise InsufficientStockError(str(line.variant_key)) from exc

        applied = AppliedPromotion(
            discount_amount=quote.discount_amount,
            order_promotion_key=quote.order_promotion_key,
            code_promotion_key=quote.code_promotion_key,
        )
        await promo.consume(applied)

        payment_key = await repository.get_payment_key(db, payment_name)
        order_code = await _unique_order_code(db)
        order = Order(
            order_code=order_code,
            order_account_key=account_key,
            order_payment_key=payment_key,
            order_order_promotion_key=quote.order_promotion_key,
            order_code_promotion_key=quote.code_promotion_key,
            order_customer_name=shipping.name.strip(),
            order_customer_phone_number=shipping.phone.strip(),
            order_customer_house_number=shipping.house_number.strip(),
            order_customer_ward=shipping.ward.strip(),
            order_customer_city=shipping.city.strip(),
            order_customer_country=shipping.country.strip(),
            order_discount_amount=quote.discount_amount,
            order_shipping_fee=quote.shipping_fee,
            order_total_price=quote.total_price,
            order_payment_status="UNPAID",
            order_status="PENDING",
        )
        await repository.create_order(db, order)

        for line in quote.lines:
            await repository.add_order_detail(
                db,
                OrderDetail(
                    order_detail_order_key=order.order_key,
                    order_detail_variant_key=line.variant_key,
                    order_detail_quantity=line.quantity,
                    order_detail_unit_price=line.unit_price,
                    order_detail_product_promotion_key=line.product_promotion_key,
                    order_detail_cost_price=line.cost_price,
                ),
            )

        await repository.add_status_history(
            db,
            order_key=order.order_key,
            from_value=None,
            to_value="PENDING",
            source="CUSTOMER",
            changed_by=account_key,
        )

        await shopping_service.remove_ordered_variants(
            db,
            account_key,
            [line.variant_key for line in quote.lines],
        )
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def place_cod_order(
    db: AsyncSession,
    *,
    account_key: UUID,
    shipping: ShippingInfo,
    inventory: InventoryGateway,
    pricing: CatalogPricing,
    promotion: PromotionGateway | None = None,
    voucher_code: str | None = None,
    expected_total: Decimal | None = None,
) -> Order:
    """UC-19: đặt hàng COD."""
    return await _place_order(
        db,
        account_key=account_key,
        payment_name="COD",
        shipping=shipping,
        inventory=inventory,
        pricing=pricing,
        promotion=promotion,
        voucher_code=voucher_code,
        expected_total=expected_total,
    )


async def place_qr_order(
    db: AsyncSession,
    *,
    account_key: UUID,
    shipping: ShippingInfo,
    inventory: InventoryGateway,
    pricing: CatalogPricing,
    promotion: PromotionGateway | None = None,
    voucher_code: str | None = None,
    expected_total: Decimal | None = None,
) -> Order:
    """UC-20: đặt hàng QR (UNPAID; hạn = created + 24h)."""
    return await _place_order(
        db,
        account_key=account_key,
        payment_name="QR",
        shipping=shipping,
        inventory=inventory,
        pricing=pricing,
        promotion=promotion,
        voucher_code=voucher_code,
        expected_total=expected_total,
    )


def _payment_deadline(order: Order, payment_name: str) -> datetime | None:
    if payment_name != "QR" or order.order_created_date is None:
        return None
    created = order.order_created_date
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return created + timedelta(hours=_QR_PAYMENT_HOURS)


def _show_qr(order: Order, payment_name: str, now: datetime | None = None) -> bool:
    if payment_name != "QR":
        return False
    if order.order_status == "CANCELLED":
        return False
    if order.order_payment_status == "PAID":
        return False
    deadline = _payment_deadline(order, payment_name)
    if deadline is None:
        return False
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return current < deadline


def _vietqr_image_url(*, amount: Decimal, transfer_content: str) -> str | None:
    """URL ảnh VietQR (UC-20). Thiếu cấu hình TK → None, UI vẫn hiện chữ CK."""
    from urllib.parse import urlencode

    bank = (Config.VIETQR_BANK_ID or "").strip()
    account = (Config.VIETQR_ACCOUNT_NO or "").strip()
    name = (Config.VIETQR_ACCOUNT_NAME or "").strip()
    if not bank or not account:
        return None
    query = urlencode(
        {
            "amount": str(int(to_vnd(amount))),
            "addInfo": transfer_content,
            "accountName": name,
        }
    )
    return f"https://img.vietqr.io/image/{bank}-{account}-compact2.png?{query}"


async def _order_lines_view(
    db: AsyncSession, order_key: UUID
) -> tuple[tuple[OrderLineView, ...], Decimal, int]:
    """Dòng hàng + nhãn/ảnh seed catalog (UI thử — shopping adapters)."""
    from app.modules.shopping import adapters as shopping_adapters

    details = await repository.list_order_details(db, order_key)
    if not details:
        return (), Decimal("0"), 0
    variant_keys = [d.order_detail_variant_key for d in details]
    display = await shopping_adapters.cart_line_display(db, variant_keys)
    lines: list[OrderLineView] = []
    subtotal = Decimal("0")
    item_count = 0
    for d in details:
        unit = to_vnd(d.order_detail_unit_price)
        qty = int(d.order_detail_quantity)
        lt = line_amount(unit, qty)
        subtotal += lt
        item_count += qty
        meta = display.get(d.order_detail_variant_key, {})
        lines.append(
            OrderLineView(
                variant_key=d.order_detail_variant_key,
                label=str(meta.get("label") or d.order_detail_variant_key),
                quantity=qty,
                unit_price=unit,
                line_total=lt,
                image_url=meta.get("image_url"),
            )
        )
    return tuple(lines), to_vnd(subtotal), item_count


async def to_order_view(
    db: AsyncSession,
    order: Order,
    *,
    include_history: bool = False,
    include_cancel_notes: bool = False,
) -> OrderView:
    payment_name = await repository.payment_name_of(db, order.order_payment_key)
    created = order.order_created_date or datetime.now(UTC)
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    show = _show_qr(order, payment_name)
    transfer = f"SOBIE{order.order_code}" if show else None
    total = to_vnd(order.order_total_price)
    history: tuple[StatusHistoryView, ...] = ()
    if include_history:
        rows = await repository.list_status_history(db, order.order_key)
        history = tuple(
            StatusHistoryView(
                from_status=row.order_status_history_from_value,
                to_status=row.order_status_history_to_value,
                source=row.order_status_history_source,
                changed_at=(
                    row.order_status_history_changed_time.replace(tzinfo=UTC)
                    if row.order_status_history_changed_time
                    and row.order_status_history_changed_time.tzinfo is None
                    else row.order_status_history_changed_time
                    or created
                ),
                note=(
                    row.order_status_history_note
                    if include_cancel_notes
                    else None
                ),
                event_label=_history_event_label(
                    to_status=row.order_status_history_to_value,
                ),
                status_label=_status_label(row.order_status_history_to_value),
            )
            for row in rows
        )
    lines, subtotal, item_count = await _order_lines_view(db, order.order_key)
    return OrderView(
        order_key=order.order_key,
        order_code=order.order_code,
        account_key=order.order_account_key,
        payment_name=payment_name,
        status=order.order_status,
        status_label=_status_label(order.order_status),
        payment_status=order.order_payment_status,
        discount_amount=to_vnd(order.order_discount_amount),
        shipping_fee=to_vnd(order.order_shipping_fee),
        total_price=total,
        customer_name=order.order_customer_name,
        customer_phone=order.order_customer_phone_number,
        customer_house_number=order.order_customer_house_number,
        customer_ward=order.order_customer_ward,
        customer_city=order.order_customer_city,
        customer_country=order.order_customer_country,
        created_at=created,
        payment_deadline=_payment_deadline(order, payment_name),
        show_qr=show,
        transfer_content=transfer,
        bank_id=((Config.VIETQR_BANK_ID or "").strip() or None) if show else None,
        bank_account_no=(
            ((Config.VIETQR_ACCOUNT_NO or "").strip() or None) if show else None
        ),
        bank_account_name=(
            ((Config.VIETQR_ACCOUNT_NAME or "").strip() or None) if show else None
        ),
        vietqr_image_url=(
            _vietqr_image_url(amount=total, transfer_content=transfer)
            if show and transfer
            else None
        ),
        status_history=history,
        lines=lines,
        subtotal=subtotal,
        item_count=item_count,
    )


def _tab_counts_from_grouped(grouped: dict[str, int]) -> dict[str, int]:
    counts = {key: 0 for key in STATUS_TABS}
    counts["all"] = sum(grouped.values())
    for status, n in grouped.items():
        for tab, codes in STATUS_TABS.items():
            if codes and status in codes:
                counts[tab] += n
    return counts


def list_badge_label(status: str) -> str:
    return LIST_STATUS_LABELS.get(status, _status_label(status))


async def list_customer_orders(
    db: AsyncSession,
    account_key: UUID,
    *,
    page: int = 1,
    page_size: int = 10,
    status_tab: str = "all",
    q: str | None = None,
    period: str = "all",
) -> tuple[list[OrderView], int, dict[str, int]]:
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 10
    tab = status_tab if status_tab in STATUS_TABS else "all"
    status_in = STATUS_TABS[tab]
    # UI hay nhập "#6930ZRG9" — bỏ # trước khi tìm.
    needle = (q or "").strip().lstrip("#").strip()
    period_key = period if period in PERIOD_OPTIONS else "all"
    days = PERIOD_OPTIONS[period_key]
    created_after = (
        datetime.now(UTC) - timedelta(days=days) if days is not None else None
    )
    # Mã đơn (chữ/số): lọc prefix ở DB. Tên SP: lọc nhẹ sau khi nạp view.
    code_like = bool(needle) and needle.replace("-", "").isalnum() and " " not in needle
    use_text_filter = bool(needle) and not code_like
    code_prefix = needle.upper() if code_like else None
    fetch_size = 200 if use_text_filter else page_size
    offset = 0 if use_text_filter else (page - 1) * page_size
    orders = await repository.list_orders_for_account(
        db,
        account_key,
        limit=fetch_size,
        offset=offset,
        status_in=status_in,
        code_prefix=code_prefix,
        created_after=created_after,
    )
    views = [await to_order_view(db, o) for o in orders]
    if use_text_filter:
        n = needle.casefold()
        views = [
            v
            for v in views
            if n in v.order_code.casefold()
            or any(n in ln.label.casefold() for ln in v.lines)
        ]
        total = len(views)
        start = (page - 1) * page_size
        views = views[start : start + page_size]
    else:
        total = await repository.count_orders_for_account(
            db,
            account_key,
            status_in=status_in,
            code_prefix=code_prefix,
            created_after=created_after,
        )
    grouped = await repository.count_orders_grouped_by_status(db, account_key)
    tab_counts = _tab_counts_from_grouped(grouped)
    return views, total, tab_counts


async def get_customer_order(
    db: AsyncSession, *, account_key: UUID, order_code: str
) -> OrderView:
    order = await repository.get_order_by_code(db, order_code)
    if order is None or order.order_account_key != account_key:
        raise OrderNotFoundError()
    # KH xem lịch sử trạng thái + thời gian; không thấy note hủy (BR / chốt NV-only)
    return await to_order_view(
        db, order, include_history=True, include_cancel_notes=False
    )


async def get_staff_order(db: AsyncSession, *, order_code: str) -> OrderView:
    """NV xem chi tiết đơn kèm lịch sử; note hủy chỉ hiện ở view này."""
    order = await repository.get_order_by_code(db, order_code)
    if order is None:
        raise OrderNotFoundError()
    return await to_order_view(
        db, order, include_history=True, include_cancel_notes=True
    )


async def cancel_order_by_customer(
    db: AsyncSession,
    *,
    account_key: UUID,
    order_code: str,
    inventory: InventoryGateway,
    promotion: PromotionGateway | None = None,
) -> Order:
    promo = promotion or NoPromotionGateway()
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None or order.order_account_key != account_key:
            raise OrderNotFoundError()
        if order.order_status not in _CUSTOMER_CANCEL_STATUSES:
            raise CancelNotAllowedError()
        await _cancel_order(
            db,
            order=order,
            source="CUSTOMER",
            changed_by=account_key,
            note=None,
            inventory=inventory,
            promotion=promo,
        )
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def cancel_order_by_employee(
    db: AsyncSession,
    *,
    employee_key: UUID,
    order_code: str,
    reason: str,
    inventory: InventoryGateway,
    promotion: PromotionGateway | None = None,
) -> Order:
    if not reason or not reason.strip() or len(reason) > 500:
        raise InvalidCancelReasonError()
    promo = promotion or NoPromotionGateway()
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None:
            raise OrderNotFoundError()
        if order.order_status not in _EMPLOYEE_CANCEL_STATUSES:
            raise CancelNotAllowedError()
        await _cancel_order(
            db,
            order=order,
            source="EMPLOYEE",
            changed_by=employee_key,
            note=reason.strip(),
            inventory=inventory,
            promotion=promo,
        )
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def _cancel_order(
    db: AsyncSession,
    *,
    order: Order,
    source: str,
    changed_by: UUID | None,
    note: str | None,
    inventory: InventoryGateway,
    promotion: PromotionGateway,
) -> Order:
    if order.order_status == "CANCELLED":
        raise CancelNotAllowedError("Đơn đã hủy")
    from_status = order.order_status
    details = await repository.list_order_details(db, order.order_key)
    for d in details:
        await inventory.restore_stock(d.order_detail_variant_key, d.order_detail_quantity)

    applied = AppliedPromotion(
        discount_amount=to_vnd(order.order_discount_amount),
        order_promotion_key=order.order_order_promotion_key,
        code_promotion_key=order.order_code_promotion_key,
    )
    await promotion.restore(applied)

    order.order_status = "CANCELLED"
    await repository.save_order(db, order)
    await repository.add_status_history(
        db,
        order_key=order.order_key,
        from_value=from_status,
        to_value="CANCELLED",
        source=source,
        changed_by=changed_by,
        note=note,
    )
    order_key = order.order_key
    # Caller đang trong transaction; trả object hiện tại (flush rồi).
    return order


async def confirm_order(
    db: AsyncSession,
    *,
    employee_key: UUID,
    order_code: str,
) -> Order:
    """UC-23: NV xác nhận; QR phải PAID."""
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None:
            raise OrderNotFoundError()
        if order.order_status != "PENDING":
            raise InvalidOrderStateError(f"Đơn đang ở trạng thái {order.order_status}")
        payment_name = await repository.payment_name_of(db, order.order_payment_key)
        if payment_name == "QR" and order.order_payment_status != "PAID":
            raise UnpaidQrConfirmError()
        order.order_status = "CONFIRMED"
        await repository.save_order(db, order)
        await repository.add_status_history(
            db,
            order_key=order.order_key,
            from_value="PENDING",
            to_value="CONFIRMED",
            source="EMPLOYEE",
            changed_by=employee_key,
        )
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def mark_order_paid_by_code(db: AsyncSession, order_code: str) -> Order:
    """Service công khai cho payment (UC-25): chỉ đơn QR PENDING + UNPAID còn hạn."""
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None:
            raise OrderNotFoundError()
        payment_name = await repository.payment_name_of(db, order.order_payment_key)
        if payment_name != "QR":
            raise InvalidOrderStateError("Chỉ đối soát thanh toán cho đơn chuyển khoản QR")
        if order.order_status != "PENDING":
            raise InvalidOrderStateError(
                f"Đơn đang ở trạng thái {order.order_status}, không đối soát được"
            )
        if order.order_payment_status != "UNPAID":
            raise InvalidOrderStateError("Đơn đã thanh toán hoặc không còn UNPAID")
        deadline = _payment_deadline(order, payment_name)
        now = datetime.now(UTC)
        if deadline is not None and now >= deadline:
            raise InvalidOrderStateError("Đơn QR đã quá hạn thanh toán")
        order.order_payment_status = "PAID"
        await repository.save_order(db, order)
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def transition_status_for_shipping(
    db: AsyncSession,
    *,
    order_code: str,
    to_status: str,
    source: str = "SHIPPING_SIMULATOR",
    note: str | None = None,
    changed_by: UUID | None = None,
) -> Order:
    """Service công khai cho shipping (UC-36 / UC-40)."""
    allowed = {
        "CONFIRMED": {"AWAITING_PICKUP"},
        "AWAITING_PICKUP": {"SHIPPING"},
        "SHIPPING": {"DELIVERED", "DELIVERY_FAILED"},
    }
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None:
            raise OrderNotFoundError()
        ok = allowed.get(order.order_status, frozenset())
        if to_status not in ok:
            raise InvalidOrderStateError()
        from_status = order.order_status
        order.order_status = to_status
        if to_status == "DELIVERED":
            payment_name = await repository.payment_name_of(db, order.order_payment_key)
            if payment_name == "COD":
                order.order_payment_status = "PAID"
        await repository.save_order(db, order)
        await repository.add_status_history(
            db,
            order_key=order.order_key,
            from_value=from_status,
            to_value=to_status,
            source=source,
            changed_by=changed_by,
            note=note,
        )
        if to_status == "DELIVERED":
            await _issue_invoice_unlocked(db, order)
        order_key = order.order_key

    loaded = await repository.get_order_by_key(db, order_key)
    assert loaded is not None
    return loaded


async def auto_cancel_overdue_qr_orders(
    db: AsyncSession,
    *,
    inventory: InventoryGateway,
    promotion: PromotionGateway | None = None,
    now: datetime | None = None,
) -> list[str]:
    """UC-24: hủy QR quá 24h chưa thanh toán. Trả danh sách order_code đã hủy."""
    promo = promotion or NoPromotionGateway()
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    cutoff = current - timedelta(hours=_QR_PAYMENT_HOURS)
    cancelled: list[str] = []
    overdue = await repository.list_overdue_unpaid_qr_orders(db, older_than=cutoff)
    for order in overdue:
        try:
            async with transaction(db):
                fresh = await repository.get_order_by_key(db, order.order_key)
                if fresh is None:
                    continue
                if (
                    fresh.order_status != "PENDING"
                    or fresh.order_payment_status != "UNPAID"
                ):
                    continue
                code = fresh.order_code
                await _cancel_order(
                    db,
                    order=fresh,
                    source="SYSTEM",
                    changed_by=None,
                    note="Quá hạn thanh toán",
                    inventory=inventory,
                    promotion=promo,
                )
                cancelled.append(code)
        except Exception:
            continue
    return cancelled


def _invoice_view(
    *,
    invoice_id: str,
    order: Order,
    created_at: datetime,
    snapshot: dict,
    payment_name: str | None = None,
) -> InvoiceView:
    return InvoiceView(
        invoice_id=invoice_id,
        order_code=order.order_code,
        created_at=created_at,
        snapshot=snapshot,
        order_status=order.order_status,
        payment_status=order.order_payment_status,
        status_label=list_badge_label(order.order_status),
    )


async def _enrich_invoice_snapshot(
    db: AsyncSession, order: Order, snapshot: dict
) -> dict:
    """Bổ sung nhãn/ảnh dòng hàng + tạm tính nếu snapshot cũ thiếu (UI UC-27)."""
    data = dict(snapshot)
    lines_view, subtotal, _ = await _order_lines_view(db, order.order_key)
    by_key = {str(ln.variant_key): ln for ln in lines_view}
    enriched: list[dict] = []
    for raw in data.get("lines") or []:
        key = str(raw.get("variant_key") or "")
        meta = by_key.get(key)
        unit = raw.get("unit_price")
        qty = int(raw.get("quantity") or (meta.quantity if meta else 0) or 0)
        unit_dec = to_vnd(Decimal(str(unit if unit is not None else (meta.unit_price if meta else 0))))
        line_total = line_amount(unit_dec, qty) if qty else Decimal("0")
        enriched.append(
            {
                "variant_key": key,
                "quantity": qty,
                "unit_price": str(unit_dec),
                "line_total": str(line_total),
                "label": raw.get("label")
                or (meta.label if meta else key),
                "image_url": raw.get("image_url")
                or (meta.image_url if meta else None),
            }
        )
    if not enriched and lines_view:
        enriched = [
            {
                "variant_key": str(ln.variant_key),
                "quantity": ln.quantity,
                "unit_price": str(ln.unit_price),
                "line_total": str(ln.line_total),
                "label": ln.label,
                "image_url": ln.image_url,
            }
            for ln in lines_view
        ]
    data["lines"] = enriched
    data.setdefault("subtotal", str(subtotal))
    data.setdefault("discount_amount", str(to_vnd(order.order_discount_amount)))
    data.setdefault("shipping_fee", str(to_vnd(order.order_shipping_fee)))
    data.setdefault("total_price", str(to_vnd(order.order_total_price)))
    data.setdefault("customer_name", order.order_customer_name)
    data.setdefault("customer_phone", order.order_customer_phone_number)
    data.setdefault(
        "address",
        {
            "house_number": order.order_customer_house_number,
            "ward": order.order_customer_ward,
            "city": order.order_customer_city,
            "country": order.order_customer_country,
        },
    )
    if not data.get("payment_method"):
        data["payment_method"] = await repository.payment_name_of(
            db, order.order_payment_key
        )
    data.setdefault("payment_status", order.order_payment_status)
    data.setdefault("shipping_method", "Giao hàng tiêu chuẩn")
    return data


async def _issue_invoice_unlocked(db: AsyncSession, order: Order) -> InvoiceView | None:
    existing = await repository.get_invoice_by_order(db, order.order_key)
    if existing is not None:
        snap = await _enrich_invoice_snapshot(
            db, order, dict(existing.invoice_snapshot_json)
        )
        return _invoice_view(
            invoice_id=existing.invoice_id,
            order=order,
            created_at=existing.invoice_created_date or datetime.now(UTC),
            snapshot=snap,
        )
    payment_name = await repository.payment_name_of(db, order.order_payment_key)
    lines_view, subtotal, _ = await _order_lines_view(db, order.order_key)
    snapshot = {
        "order_code": order.order_code,
        "payment_method": payment_name,
        "payment_status": order.order_payment_status,
        "customer_name": order.order_customer_name,
        "customer_phone": order.order_customer_phone_number,
        "address": {
            "house_number": order.order_customer_house_number,
            "ward": order.order_customer_ward,
            "city": order.order_customer_city,
            "country": order.order_customer_country,
        },
        "shipping_method": "Giao hàng tiêu chuẩn",
        "subtotal": str(subtotal),
        "discount_amount": str(to_vnd(order.order_discount_amount)),
        "shipping_fee": str(to_vnd(order.order_shipping_fee)),
        "total_price": str(to_vnd(order.order_total_price)),
        "lines": [
            {
                "variant_key": str(ln.variant_key),
                "quantity": ln.quantity,
                "unit_price": str(ln.unit_price),
                "line_total": str(ln.line_total),
                "label": ln.label,
                "image_url": ln.image_url,
            }
            for ln in lines_view
        ],
    }
    invoice_id = f"HD-{order.order_code}"
    inv = await repository.create_invoice(
        db, invoice_id=invoice_id, order_key=order.order_key, snapshot=snapshot
    )
    return _invoice_view(
        invoice_id=inv.invoice_id,
        order=order,
        created_at=inv.invoice_created_date or datetime.now(UTC),
        snapshot=snapshot,
    )


async def issue_invoice_for_delivered(
    db: AsyncSession, order_code: str
) -> InvoiceView:
    """UC-26: gọi khi đơn DELIVERED (idempotent)."""
    async with transaction(db):
        order = await repository.get_order_by_code(db, order_code)
        if order is None:
            raise OrderNotFoundError()
        if order.order_status != "DELIVERED":
            raise InvalidOrderStateError("Chỉ xuất hóa đơn khi giao thành công")
        payment_name = await repository.payment_name_of(db, order.order_payment_key)
        if payment_name == "COD" and order.order_payment_status != "PAID":
            order.order_payment_status = "PAID"
            await repository.save_order(db, order)
        view = await _issue_invoice_unlocked(db, order)
        assert view is not None
        return view


async def get_invoice_for_customer(
    db: AsyncSession, *, account_key: UUID, order_code: str
) -> InvoiceView:
    order = await repository.get_order_by_code(db, order_code)
    if order is None or order.order_account_key != account_key:
        raise OrderNotFoundError()
    inv = await repository.get_invoice_by_order(db, order.order_key)
    if inv is None:
        raise OrderNotFoundError()
    snap = await _enrich_invoice_snapshot(
        db, order, dict(inv.invoice_snapshot_json)
    )
    return _invoice_view(
        invoice_id=inv.invoice_id,
        order=order,
        created_at=inv.invoice_created_date or datetime.now(UTC),
        snapshot=snap,
    )


async def get_invoice_for_staff(db: AsyncSession, invoice_id: str) -> InvoiceView:
    inv = await repository.get_invoice_by_id(db, invoice_id)
    if inv is None:
        raise OrderNotFoundError()
    order = await repository.get_order_by_key(db, inv.invoice_order_key)
    if order is None:
        raise OrderNotFoundError()
    snap = await _enrich_invoice_snapshot(
        db, order, dict(inv.invoice_snapshot_json)
    )
    return _invoice_view(
        invoice_id=inv.invoice_id,
        order=order,
        created_at=inv.invoice_created_date or datetime.now(UTC),
        snapshot=snap,
    )
