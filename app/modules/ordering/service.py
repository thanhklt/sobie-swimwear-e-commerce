"""Tầng Service của module ordering: điều phối checkout, vòng đời đơn hàng và số liệu bán hàng.

Service công khai cho module khác:
- Đổi trạng thái đơn khi bàn giao / vận chuyển (cho shipping).
- Tìm đơn QR theo order_code và đánh dấu Đã thanh toán (cho payment).
- Đọc số liệu bán hàng và số đơn theo trạng thái qua get_sales_stats() (cho reporting).

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service/facade của module đó.
"""

from __future__ import annotations

import hmac
import json
import logging
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config.settings import Config
from app.config.store import STORE_SHIPPING_FEE
from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.catalog.facade import get_cart_variants
from app.modules.identity import facade as identity_service
from app.modules.inventory import facade as inventory_facade
from app.modules.ordering import repository
from app.modules.promotion import facade as promotion_facade
from app.modules.ordering.schemas import OrderLine, SalesStats, ShippingInfo
from app.modules.promotion import service as promotion_service
from app.modules.shopping import facade as shopping_facade
from app.utils import discounted_price


logger = logging.getLogger(__name__)
_INVOICE_RETRY_DELAY = timedelta(seconds=30)


async def delivered_variant_sales(db, since: datetime):
    return await repository.delivered_variant_sales(db, since)


ORDER_STATUS_LABELS = {
    "PENDING": "Chờ xác nhận",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

LIST_STATUS_LABELS = {
    "PENDING": "Chờ xác nhận",
    "CONFIRMED": "Đang xử lý",
    "AWAITING_PICKUP": "Đang xử lý",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

LIST_TAB_LABELS = {
    "PENDING": "Chờ xác nhận",
    "PROCESSING": "Đang xử lý",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

_LIST_TAB_STATUSES = {
    "PENDING": ("PENDING",),
    "PROCESSING": ("CONFIRMED", "AWAITING_PICKUP"),
    "SHIPPING": ("SHIPPING",),
    "DELIVERED": ("DELIVERED",),
    "DELIVERY_FAILED": ("DELIVERY_FAILED",),
    "CANCELLED": ("CANCELLED",),
}

_ORDERS_PAGE_SIZE = 10
_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_TIMELINE_STEPS = (
    ("PENDING", "Đã đặt hàng"),
    ("CONFIRMED", "Đã xác nhận"),
    ("SHIPPING", "Đang giao hàng"),
    ("DELIVERED", "Đã giao hàng"),
)
_TIMELINE_INDEX = {
    "PENDING": 0,
    "CONFIRMED": 1,
    "AWAITING_PICKUP": 1,
    "SHIPPING": 2,
    "DELIVERED": 3,
    "DELIVERY_FAILED": 3,
}


def _vietqr_image_url(*, amount: int, transfer_content: str) -> str | None:
    bank = (Config.VIETQR_BANK_ID or "").strip()
    account = (Config.VIETQR_ACCOUNT_NO or "").strip()
    name = (Config.VIETQR_ACCOUNT_NAME or "").strip()
    if not bank or not account:
        return None
    query = urlencode({
        "amount": str(int(amount)),
        "addInfo": transfer_content,
        "accountName": name,
    })
    return f"https://img.vietqr.io/image/{bank}-{account}-compact2.png?{query}"


class EmptyCartError(Exception):
    pass


class MissingShippingInfoError(Exception):
    pass


class InsufficientStockError(Exception):
    pass


class DiscountChangedError(Exception):
    pass


# UC-37 Xem dashboard — Main Flow 3.1–3.4, AC-1–AC-3 và AC-9
# specs/use-cases/reporting/UC-37-view-dashboard.md
async def get_sales_stats(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> SalesStats:
    return await repository.get_sales_stats(db, starts_at, ends_before)


# UC-37 Xem dashboard — Thống kê doanh thu theo variant/quý: AC-12–AC-15 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_variant_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    return await repository.get_variant_revenues(db, starts_at, ends_before)


async def get_customer_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID, int]:
    return await repository.get_customer_revenues(db, starts_at, ends_before)


async def get_staff_revenues(
    db: AsyncSession, starts_at: datetime, ends_before: datetime
) -> dict[UUID | None, int]:
    return await repository.get_staff_revenues(db, starts_at, ends_before)


async def preview_checkout(session_factory, account_key):
    async with session_factory() as db:
        return await shopping_facade.get_checkout_items(db, account_key)


def _new_order_code() -> str:
    return "".join(secrets.choice(_CROCKFORD) for _ in range(8))


def _quote_token(account_key, lines, discount, shipping_fee: int, voucher_code: str | None) -> str:
    """Ký đúng báo giá khách đã xem, độc lập với số lượt sử dụng ưu đãi."""
    payload = json.dumps(
        [
            str(account_key), sorted(lines), voucher_code,
            discount["selected_source"], str(discount.get("selected_promotion_key") or ""),
            int(discount.get("selected_discount") or 0), shipping_fee,
        ],
        separators=(",", ":"),
    )
    return hmac.digest(Config.SECRET_KEY.encode(), ("checkout-quote:" + payload).encode(), "sha256").hex()


# UC-19 Đặt hàng COD / UC-20 Đặt hàng QR — Báo giá checkout trước khi đặt (specs/use-cases/ordering/UC-19-place-order-cod.md)
# UC-31 Tính mức giảm cho đơn hàng — Ghép quote khuyến mãi (specs/use-cases/promotion/UC-31-calculate-order-discount.md)
async def build_checkout_quote(
    session_factory, account_key, *, voucher_code: str | None = None,
    guest_quantities: dict[UUID, int] | None = None,
):
    code = (voucher_code or "").strip() or None
    async with session_factory() as db:
        # Đặt tên key `lines` (không dùng `items`) — Jinja `quote.items` sẽ trúng method dict.items.
        if account_key is None:
            lines = await shopping_facade.get_guest_cart_items(db, guest_quantities or {})
            profile = None
        else:
            lines = await shopping_facade.get_checkout_items(db, account_key)
            profile = await identity_service.account_checkout_profile(db, account_key)
        cart = shopping_facade.summarize_cart_lines(lines)
        subtotal = cart["subtotal"]
        discount = (
            await promotion_service.quote_order_discount(db, subtotal, voucher_code=code)
            if cart["cart_count"]
            else {
                "selected_discount": 0,
                "selected_source": "NONE",
                "selected_promotion_label": "Không có ưu đãi đơn hàng",
                "notice": None,
            }
        )
    shipping_fee = int(STORE_SHIPPING_FEE)
    discount_amount = int(discount.get("selected_discount") or 0)
    blocked = any(not line["sellable"] or line["quantity"] > line["available"] for line in lines)
    quote_token = None
    if account_key is not None and lines and not blocked:
        quote_token = _quote_token(
            account_key,
            (
                (line["variant_key"], line["quantity"], line["original_unit_price"], line["line_total"],
                 line["product_promotion_key"] or "")
                for line in lines
            ),
            discount, shipping_fee, code,
        )
    return {
        "lines": lines,
        "quote_token": quote_token,
        "item_count": cart["cart_count"],
        "has_blocked_lines": blocked,
        "subtotal": subtotal,
        "original_subtotal": cart["original_subtotal"],
        "product_discount": cart["product_discount"],
        "shipping_fee": shipping_fee,
        "discount_amount": discount_amount,
        "selected_source": discount["selected_source"],
        "discount_label": discount.get("selected_promotion_label"),
        "discount_notice": discount.get("notice"),
        "voucher_code": code or "",
        "total_price": subtotal - discount_amount + shipping_fee,
        "profile": profile,
        "profile_ready": bool(profile and profile.get("complete")),
        "cart_empty": len(lines) == 0,
    }


async def preview_cart_discount(
    session_factory, account_key, *, voucher_code: str | None = None,
    guest_quantities: dict[UUID, int] | None = None,
):
    """Preview UC-31 cho giỏ / checkout mà không tạo đơn."""
    return await build_checkout_quote(
        session_factory, account_key, voucher_code=voucher_code, guest_quantities=guest_quantities,
    )


def _allocate_net_amounts(lines: list[OrderLine], subtotal: int, discount: int) -> dict[UUID, int]:
    """Phân bổ giảm giá của đơn theo tiền hàng từng dòng sau khuyến mãi sản phẩm."""
    if discount == 0:
        return {line.variant_key: line.subtotal for line in lines}

    # Phân bổ phần nguyên trước, rồi bù mỗi dòng tối đa một đồng theo phần dư.
    net_amounts = {}
    remainders = {}
    undistributed = discount
    for line in lines:
        share, remainder = divmod(line.subtotal * discount, subtotal)
        net_amounts[line.variant_key] = line.subtotal - share
        remainders[line.variant_key] = remainder
        undistributed -= share
    for variant_key in sorted(remainders, key=lambda key: (-remainders[key], key))[:undistributed]:
        net_amounts[variant_key] -= 1
    return net_amounts


# UC-19 Đặt hàng COD — Xóa cache sau commit nếu hết tồn kho hoặc hết lượt voucher (specs/use-cases/ordering/UC-19-place-order-cod.md)
# UC-20 Đặt hàng QR — Dùng cùng transaction đặt hàng và điều kiện xóa cache (specs/use-cases/ordering/UC-20-place-order-qr.md)
async def _place_order(
    session_factory, *, account_key, payment_name: str, shipping: dict,
    voucher_code: str | None = None, previous_quote: dict | None = None,
):
    try:
        recipient = ShippingInfo.model_validate(shipping)
    except ValidationError as exc:
        labels = {
            "name": "tên người nhận", "phone": "số điện thoại nhận hàng", "house_number": "địa chỉ cụ thể",
            "ward": "phường/xã", "city": "tỉnh/thành phố",
        }
        missing = [label for field, label in labels.items() if not str(shipping.get(field) or "").strip()]
        if missing:
            raise MissingShippingInfoError(f"Vui lòng nhập {', '.join(missing)}.") from exc
        raise MissingShippingInfoError("Vui lòng nhập thông tin nhận hàng đầy đủ và hợp lệ.") from exc
    code = (voucher_code or "").strip() or None

    async with session_factory() as db, transaction(db):
        quantities = await shopping_facade.list_cart_variant_quantities(db, account_key, for_update=True)
        if not quantities:
            raise EmptyCartError("Giỏ hàng trống.")

        stock = await catalog_facade.lock_stock(db, quantities, mode="update")
        variants = await get_cart_variants(db, quantities)
        product_promotions = await promotion_service.product_promotions_for_products(
            db, {variant.variant_product_key for variant in variants.values() if variant.sellable},
        )
        lines: list[OrderLine] = []
        product_lines = []
        subtotal = 0
        for variant_key, quantity in quantities.items():
            variant = variants.get(variant_key)
            if variant is None:
                raise InsufficientStockError("Có sản phẩm không còn bán.")
            locked = stock.get(variant_key)
            available = locked["quantity"] if locked is not None else 0
            if not variant.sellable or quantity > available:
                label = f"{variant.product_name} (size {variant.size_name})"
                if not variant.sellable:
                    raise InsufficientStockError(f"{label} không còn được bán.")
                raise InsufficientStockError(f"Không đủ tồn cho {label}.")
            unit_price = int(variant.variant_sell_price or 0)
            cost_price = int(await catalog_facade.get_cost_price(db, variant_key) or 0)
            product_promotion = product_promotions.get(variant.variant_product_key)
            product_promotion_key = None
            sale_price = unit_price
            if product_promotion is not None:
                product_promotion_key = product_promotion["promotion_key"]
                percentage = product_promotion["discount_percentage"]
                sale_price = discounted_price(unit_price, percentage)
                product_lines.append((unit_price, quantity, percentage))
            line_subtotal = sale_price * quantity
            lines.append(OrderLine(variant_key, quantity, unit_price, cost_price, line_subtotal, product_promotion_key))
            subtotal += line_subtotal

        valid_previous_quote = (
            previous_quote is not None
            and type(previous_quote.get("subtotal")) is int
            and type(previous_quote.get("selected_discount")) is int
            and previous_quote.get("selected_source") in ("NONE", "ORDER", "CODE")
        )
        discount = await promotion_facade.confirm_order_discount(
            db, subtotal, voucher_code=code,
            previous_quote=previous_quote if valid_previous_quote else None,
            product_lines=product_lines,
        )
        if code and discount.get("voucher_error"):
            raise DiscountChangedError(discount["notice"])
        if (
            not valid_previous_quote
            or previous_quote["subtotal"] != subtotal
            or discount.get("requires_reconfirm")
        ):
            raise DiscountChangedError(
                "Vui lòng xác nhận lại tổng thanh toán trước khi đặt hàng."
            )
        shipping_fee = int(STORE_SHIPPING_FEE)
        if payment_name == "COD":
            submitted_token = previous_quote.get("quote_token")
            current_token = _quote_token(
                account_key,
                (
                    (str(line.variant_key), line.quantity, line.unit_price, line.subtotal,
                     str(line.product_promotion_key or ""))
                    for line in lines
                ),
                discount, shipping_fee, code,
            )
            if not isinstance(submitted_token, str) or not submitted_token.isascii() or not hmac.compare_digest(
                submitted_token, current_token,
            ):
                raise DiscountChangedError("Vui lòng xác nhận lại tổng thanh toán trước khi đặt hàng.")
        discount_amount = int(discount.get("selected_discount") or 0)
        net_amounts = _allocate_net_amounts(lines, subtotal, discount_amount)
        total_price = subtotal - discount_amount + shipping_fee
        payment_key = await repository.payment_key_by_name(db, payment_name)
        order_promo_key = (
            discount.get("selected_promotion_key")
            if discount.get("selected_source") == "ORDER"
            else None
        )
        code_promo_key = (
            discount.get("selected_promotion_key")
            if discount.get("selected_source") == "CODE"
            else None
        )

        for _ in range(8):
            order_code = _new_order_code()
            if not await repository.order_code_exists(db, order_code):
                break
        else:
            raise RuntimeError("Không tạo được mã đơn.")

        selected_promotion_key = discount.get("selected_promotion_key")
        voucher_exhausted = False
        if selected_promotion_key:
            consumed = await promotion_facade.consume_promotion(db, selected_promotion_key)
            if not consumed:
                raise DiscountChangedError(
                    "Khuyến mãi vừa hết lượt hoặc không còn hiệu lực. Vui lòng xác nhận lại tổng thanh toán."
                )
            voucher_exhausted = code_promo_key is not None and consumed == "EXHAUSTED"

        stock_exhausted = False
        for line in lines:
            try:
                await catalog_facade.deduct_stock(db, line.variant_key, line.quantity)
            except ValueError as exc:
                raise InsufficientStockError(str(exc)) from exc
            if stock[line.variant_key]["quantity"] == line.quantity > 0:
                stock_exhausted = True

        order = await repository.create_customer_order(
            db,
            order_code=order_code,
            account_key=account_key,
            payment_key=payment_key,
            shipping=recipient.model_dump(),
            shipping_fee=shipping_fee,
            total_price=total_price,
            discount_amount=discount_amount,
            order_promotion_key=order_promo_key,
            code_promotion_key=code_promo_key,
        )
        for line in lines:
            await repository.add_order_detail(
                db,
                order_key=order["order_key"],
                variant_key=line.variant_key,
                quantity=line.quantity,
                unit_price=line.unit_price,
                cost_price=line.cost_price,
                net_amount=net_amounts[line.variant_key],
                product_promotion_key=line.product_promotion_key,
            )
        await repository.add_status_history(
            db,
            order_key=order["order_key"],
            to_value="PENDING",
            source="CUSTOMER",
            changed_by=account_key,
        )
        await shopping_facade.remove_ordered_variants(
            db, account_key, [line.variant_key for line in lines]
        )
    if stock_exhausted:
        await catalog_facade.invalidate_product_list()
    if voucher_exhausted:
        await catalog_facade.invalidate_home_vouchers()
    return order


# UC-19 Đặt hàng thanh toán COD (specs/use-cases/ordering/UC-19-place-order-cod.md)
async def place_cod_order(
    session_factory, *, account_key, shipping: dict, voucher_code: str | None = None,
    previous_quote: dict | None = None,
):
    return await _place_order(
        session_factory,
        account_key=account_key,
        payment_name="COD",
        shipping=shipping,
        voucher_code=voucher_code,
        previous_quote=previous_quote,
    )


# UC-20 Đặt hàng thanh toán chuyển khoản QR (specs/use-cases/ordering/UC-20-place-order-qr.md)
async def place_qr_order(
    session_factory, *, account_key, shipping: dict, voucher_code: str | None = None,
    previous_quote: dict | None = None,
):
    return await _place_order(
        session_factory,
        account_key=account_key,
        payment_name="QR",
        shipping=shipping,
        voucher_code=voucher_code,
        previous_quote=previous_quote,
    )


# UC-21 Theo dõi đơn hàng — Main 1 (specs/use-cases/ordering/UC-21-track-order.md)
async def list_customer_orders(
    session_factory, account_key, *, status: str | None = None, page: int = 1,
    q: str = "", days: int | None = None,
):
    statuses = _LIST_TAB_STATUSES.get(status)
    created_since = datetime.now(UTC) - timedelta(days=days) if days is not None else None
    async with session_factory() as db:
        matching_variant_keys = await catalog_facade.find_variant_keys_by_product_name(db, q) if q else []
        filters = {"q": q, "matching_variant_keys": matching_variant_keys, "created_since": created_since}
        raw_counts = await repository.count_orders_for_account(db, account_key, **filters)
        total_count = sum(raw_counts.values())
        counts = {tab: sum(raw_counts.get(code, 0) for code in codes) for tab, codes in _LIST_TAB_STATUSES.items()}
        filtered_count = counts[status] if statuses else total_count
        pages = max(1, (filtered_count + _ORDERS_PAGE_SIZE - 1) // _ORDERS_PAGE_SIZE)
        page = min(page, pages)
        rows = await repository.list_orders_for_account(
            db, account_key, statuses=statuses, limit=_ORDERS_PAGE_SIZE, offset=(page - 1) * _ORDERS_PAGE_SIZE,
            **filters,
        )
        line_map = await repository.order_line_summaries_for_account(db, account_key, [row["order_code"] for row in rows])
        variant_keys = [vk for lines in line_map.values() for vk, _qty in lines]
        variants = await get_cart_variants(db, variant_keys) if variant_keys else {}
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    orders = []
    for row in rows:
        code = row["order_code"]
        lines = line_map.get(code, [])
        names = []
        thumbs = []
        item_count = 0
        for variant_key, quantity in lines:
            item_count += int(quantity)
            variant = variants.get(variant_key)
            if variant is None:
                continue
            names.append(variant.product_name)
            image = getattr(variant, "image_url", None)
            if image and len(thumbs) < 2:
                thumbs.append(image)
        orders.append({
            **row,
            "status_label": LIST_STATUS_LABELS.get(row["order_status"], row["order_status"]),
            "payment_status_label": _payment_status_label(row["order_payment_status"]),
            "created_label": row["order_created_date"].astimezone(tz).strftime("%d/%m/%Y %H:%M"),
            "total_label": f'{int(row["order_total_price"]):,}'.replace(",", ".") + "₫",
            "item_count": item_count,
            "names_label": ", ".join(names[:2]) + ("…" if len(names) > 2 else ""),
            "thumbs": thumbs,
            "extra_thumbs": max(0, len(lines) - len(thumbs)),
        })
    return {
        "orders": orders,
        "counts": counts,
        "total_count": total_count,
        "page": page,
        "pages": pages,
    }


def _payment_status_label(status: str) -> str:
    return "Đã thanh toán" if status == "PAID" else "Chưa thanh toán"


def net_line_amounts(row: dict) -> dict:
    """Phân bổ thành tiền đã giảm thành các nhóm đơn giá nguyên VND."""
    original = int(row["order_detail_unit_price"])
    quantity = int(row["order_detail_quantity"])
    net = int(row["order_detail_net_amount"])
    unit_price, remainder = divmod(net, quantity)
    groups = [{"quantity": quantity - remainder, "unit_price": unit_price}]
    if remainder:
        groups.append({"quantity": remainder, "unit_price": unit_price + 1})
    return {
        "original_unit_price": original,
        "quantity": quantity,
        "unit_price_groups": groups,
        "line_discount": max(0, original * quantity - net),
        "line_total": net,
    }


# UC-21 Theo dõi đơn hàng — Chi tiết đơn của khách (specs/use-cases/ordering/UC-21-track-order.md)
async def get_customer_order(session_factory, account_key, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db:
        order = await repository.get_order_for_account(db, account_key, code)
        if order is None:
            return None
        details = await repository.list_order_details(db, order["order_key"])
        history_rows = await repository.list_status_history(db, order["order_key"])
        variants = await get_cart_variants(
            db, [row["order_detail_variant_key"] for row in details]
        ) if details else {}
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    lines = []
    original_subtotal = 0
    for row in details:
        variant = variants.get(row["order_detail_variant_key"])
        amounts = net_line_amounts(row)
        original_subtotal += amounts["original_unit_price"] * amounts["quantity"]
        lines.append({
            "name": variant.product_name if variant else "Sản phẩm",
            "size": variant.size_name if variant else "",
            "quantity": amounts["quantity"],
            "original_unit_price": amounts["original_unit_price"],
            "unit_price_groups": amounts["unit_price_groups"],
            "line_discount": amounts["line_discount"],
            "line_total": amounts["line_total"],
            "image_url": getattr(variant, "image_url", None) if variant else None,
        })
    status_times = {}
    for row in history_rows:
        to_value = row["order_status_history_to_value"]
        status_times[to_value] = row["order_status_history_changed_time"].astimezone(tz)
    if "PENDING" not in status_times:
        status_times["PENDING"] = order["order_created_date"].astimezone(tz)
    status = order["order_status"]
    cur_idx = _TIMELINE_INDEX.get(status, -1)
    timeline = []
    steps = _TIMELINE_STEPS
    if status == "DELIVERY_FAILED":
        steps = steps[:-1] + ((status, LIST_STATUS_LABELS[status]),)
    for idx, (step_code, label) in enumerate(steps):
        done = cur_idx >= 0 and idx < cur_idx
        current = cur_idx >= 0 and idx == cur_idx
        ts = status_times.get(step_code)
        timeline.append({
            "code": step_code,
            "label": label,
            "done": done,
            "current": current,
            "time_label": ts.strftime("%H:%M - %d/%m") if ts and (done or current) else "",
        })
    total = int(order["order_total_price"])
    discount = int(order["order_discount_amount"] or 0)
    shipping_fee = int(order["order_shipping_fee"])
    payment_name = order["payment_name"]
    unpaid = order["order_payment_status"] != "PAID"
    deadline = order["order_created_date"] + timedelta(hours=24)
    expired = datetime.now(UTC) >= deadline
    show_qr = payment_name == "QR" and unpaid and status == "PENDING" and not expired
    transfer = f"SOBIE{order['order_code']}"
    if payment_name == "COD":
        payment_label = "Thanh toán khi nhận hàng (COD)"
        payment_note = f"Bạn sẽ thanh toán {total:,}".replace(",", ".") + "₫ khi nhận hàng."
    else:
        payment_label = "Chuyển khoản QR"
        if show_qr:
            payment_note = f"Thanh toán trước {deadline.astimezone(tz).strftime('%d/%m/%Y %H:%M')}."
        elif not unpaid:
            payment_note = "Đã nhận chuyển khoản."
        elif expired:
            payment_note = "Đơn hàng đã hết hạn thanh toán."
        else:
            payment_note = "Chờ xác nhận chuyển khoản."
    return {
        **order,
        "status_label": LIST_STATUS_LABELS.get(status, status),
        "created_label": order["order_created_date"].astimezone(tz).strftime("%d/%m/%Y lúc %H:%M"),
        "total_label": f"{total:,}".replace(",", ".") + "₫",
        "subtotal": original_subtotal,
        "product_discount": original_subtotal - (total - shipping_fee + discount),
        "discount_amount": discount,
        "shipping_fee": shipping_fee,
        "address": ", ".join(
            filter(
                None,
                [
                    order["order_customer_house_number"],
                    order["order_customer_ward"],
                    order["order_customer_city"],
                ],
            )
        ),
        "lines": lines,
        "timeline": timeline,
        "cancelled": status == "CANCELLED",
        "show_qr": show_qr,
        "transfer_content": transfer,
        "vietqr_image_url": (
            _vietqr_image_url(amount=total, transfer_content=transfer) if show_qr else None
        ),
        "bank_account_no": (Config.VIETQR_ACCOUNT_NO or "").strip() if show_qr else None,
        "bank_account_name": (Config.VIETQR_ACCOUNT_NAME or "").strip() if show_qr else None,
        "payment_deadline": deadline.astimezone(tz).strftime("%d/%m/%Y %H:%M"),
        "payment_label": payment_label,
        "payment_note": payment_note,
        "payment_status_label": _payment_status_label(order["order_payment_status"]),
    }


# UC-36 Cập nhật trạng thái giao hàng — Nguồn danh sách đơn giả lập (specs/use-cases/shipping/UC-36-update-shipment-status.md)
async def list_shipping_orders(db):
    async with transaction(db):
        rows = await repository.shipping_orders(db)
    return [
        {
            "order_code": row["order_code"],
            "status": row["order_status"],
            "status_label": ORDER_STATUS_LABELS[row["order_status"]],
        }
        for row in rows
    ]


class ShippingStatusConflict(ValueError):
    def __init__(self, status: str):
        self.status = status
        self.status_label = ORDER_STATUS_LABELS[status]
        super().__init__(f"Đơn đang ở trạng thái {self.status_label}; không thể thực hiện thao tác này.")


# UC-36 Cập nhật trạng thái giao hàng — Xóa cache sau khi cộng tồn thành công (specs/use-cases/shipping/UC-36-update-shipment-status.md)
# UC-35 Tự cộng lại tồn kho khi giao không thành công — Hoàn tồn cùng transaction cập nhật đơn (specs/use-cases/inventory/UC-35-restock-failed-delivery.md)
async def update_shipping_status(db, order_code: str, action: str) -> str:
    transitions = {
        "received": ("AWAITING_PICKUP", "SHIPPING"),
        "delivered": ("SHIPPING", "DELIVERED"),
        "failed": ("SHIPPING", "DELIVERY_FAILED"),
    }
    if action not in transitions:
        raise ValueError("Thao tác giao hàng không hợp lệ.")
    old_status, new_status = transitions[action]
    stock_restored = False
    async with transaction(db):
        order = await repository.shipping_order_for_update(db, order_code.strip().upper())
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        if order["order_status"] != old_status:
            raise ShippingStatusConflict(order["order_status"])
        if new_status == "DELIVERY_FAILED":
            lines = await repository.order_lines_for_delivery(db, order["order_key"])
            stock_restored = await inventory_facade.restore_failed_delivery_stock(
                db, [(line["order_detail_variant_key"], line["order_detail_quantity"]) for line in lines]
            )
        if new_status == "DELIVERED":
            await repository.mark_delivered_cod_paid(db, order["order_key"])
            await repository.enqueue_invoice(db, order["order_key"])
        await repository.update_shipping_status(db, order["order_key"], old_status, new_status)
    if new_status == "DELIVERED":
        try:
            await process_pending_invoice(db, order_key=order["order_key"])
        except Exception:
            logger.exception("Could not run invoice task for order %s", order_code)
    if stock_restored:
        await catalog_facade.invalidate_product_list()
    return ORDER_STATUS_LABELS[new_status]


async def _build_invoice_snapshot(db, order: dict) -> dict:
    lines = await repository.order_lines_for_delivery(db, order["order_key"])
    variants = await catalog_facade.invoice_variant_details(
        db, [line["order_detail_variant_key"] for line in lines]
    )
    items = []
    subtotal = 0
    for line in lines:
        variant = variants.get(line["order_detail_variant_key"], {})
        amounts = net_line_amounts(line)
        subtotal += amounts["original_unit_price"] * amounts["quantity"]
        groups = amounts["unit_price_groups"]
        items.append({
            "product_name": variant.get("product_name", "Sản phẩm"),
            "variant_id": variant.get("variant_id"),
            "color": variant.get("color_name"),
            "size": variant.get("size_name"),
            "image_url": variant.get("image_url"),
            "unit_price": amounts["original_unit_price"],
            "discounted_unit_price": groups[0]["unit_price"] if len(groups) == 1 else None,
            "unit_price_groups": groups,
            "quantity": amounts["quantity"],
            "discount_amount": amounts["line_discount"],
            "line_total": amounts["line_total"],
        })
    order_discount = int(order["order_discount_amount"] or 0)
    shipping_fee = int(order["order_shipping_fee"])
    total_payment = int(order["order_total_price"])
    return {
        "order_code": order["order_code"],
        "created_at": datetime.now(UTC).isoformat(),
        "items": items,
        "subtotal": subtotal,
        "product_discount": max(0, subtotal - (total_payment - shipping_fee + order_discount)),
        "order_discount": order_discount,
        "shipping_fee": shipping_fee,
        "total_payment": total_payment,
        "customer": {
            "name": order["order_customer_name"],
            "phone": order["order_customer_phone_number"],
            "address": ", ".join(
                filter(
                    None,
                    [
                        order["order_customer_house_number"],
                        order["order_customer_ward"],
                        order["order_customer_city"],
                        order.get("order_customer_country"),
                    ],
                )
            ),
            "email": await identity_service.account_email(db, order["order_account_key"]),
        },
        "payment_method": order["payment_name"],
        "payment_status": order["order_payment_status"],
    }


# UC-26 Tự xuất hóa đơn — Claim job và tạo snapshot hóa đơn (specs/use-cases/ordering/UC-26-issue-invoice.md)
async def process_pending_invoice(db, *, order_key: UUID | None = None) -> bool:
    """Claim one task and retain it for another attempt if issuing the invoice fails."""
    async with transaction(db):
        job = await repository.claim_invoice(db, order_key=order_key)
        if job is None:
            return False
        key = job.invoice_job_order_key
        try:
            async with db.begin_nested():
                if not await repository.invoice_exists_for_order(db, key):
                    order = await repository.get_delivered_order_for_invoice(db, key)
                    snapshot = await _build_invoice_snapshot(db, order)
                    await repository.create_delivery_invoice(db, order, snapshot)
        except Exception:
            job.invoice_job_retry_at = datetime.now(UTC) + _INVOICE_RETRY_DELAY
            logger.exception("Invoice issuance failed for order %s; scheduled another attempt", key)
        else:
            await db.delete(job)
    return True


# UC-40 Bàn giao đơn cho vận chuyển — E1/E2 trạng thái và đơn không tồn tại (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def handoff_order(db, order_code: str, employee_key) -> bool:
    """E2 LookupError khi không có đơn; E1 ValueError kèm trạng thái thực tế."""
    async with transaction(db):
        normalized_code = order_code.strip().upper()
        order_key = await repository.handoff_order(db, normalized_code, employee_key)
        if order_key is not None:
            return True
        current_status = await repository.order_status_by_code(db, normalized_code)
        if current_status is None:
            raise LookupError("Không tìm thấy đơn.")
        label = ORDER_STATUS_LABELS.get(current_status, current_status)
        raise ValueError(
            f"Đơn đang ở trạng thái «{label}»; chỉ bàn giao được khi đơn «Đã xác nhận»."
        )
# UC-40 Bàn giao đơn cho vận chuyển — Danh sách đơn Đã xác nhận (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def list_confirmed_orders(db):
    async with transaction(db):
        rows = await repository.confirmed_orders(db)
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    return [{**row, "order_created_date": row["order_created_date"].astimezone(tz)} for row in rows]
