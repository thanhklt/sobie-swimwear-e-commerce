"""Tầng Service của module ordering: điều phối checkout và vòng đời đơn hàng.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service/facade của module đó.
"""

from __future__ import annotations

import json
import secrets
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from app.config.settings import Config
from app.config.store import STORE_SHIPPING_FEE
from app.database.transaction import transaction
from app.modules.catalog import service as catalog_service
from app.modules.catalog.facade import get_cart_variants
from app.modules.identity import facade as identity_service
from app.modules.inventory import service as inventory_service
from app.modules.ordering import repository
from app.modules.ordering.schemas import parse_cancel_reason
from app.modules.promotion import service as promotion_service
from app.modules.shopping import service as shopping_service
from app.modules.shopping.service import get_checkout_items
from app.utils import discounted_price

ORDER_STATUS_LABELS = {
    "PENDING": "Chờ xác nhận",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

# Nhãn vận hành cho Nhân viên. Khách vẫn dùng ORDER_STATUS_LABELS / LIST_STATUS_LABELS.
STAFF_ORDER_STATUS_LABELS = {
    "PENDING": "Chưa xử lý",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao hàng",
    "DELIVERED": "Đã giao hàng",
    "DELIVERY_FAILED": "Giao không thành công",
    "CANCELLED": "Đã hủy",
}
STAFF_CANCELLABLE = frozenset({"PENDING", "CONFIRMED", "AWAITING_PICKUP"})
STAFF_PAGE_SIZE = 20
STAFF_INVOICE_PAGE_SIZE = 5  # [GD] UI quản lý HĐ: 5/trang (UC-27 list trước đây dùng 20)
STAFF_TIME_PRESETS = (
    ("all", "Tất cả thời gian"),
    ("today", "Hôm nay"),
    ("last_7", "7 ngày gần đây"),
    ("last_30", "30 ngày gần đây"),
    ("last_90", "90 ngày gần đây"),
    ("this_month", "Tháng này"),
    ("last_month", "Tháng trước"),
    ("custom", "Tùy chỉnh"),
)
# [GD] UI Hóa đơn: rút gọn preset thời gian so với UC-27 (bỏ 30/90 ngày trên dropdown).
STAFF_INVOICE_TIME_PRESETS = (
    ("all", "Tất cả thời gian"),
    ("today", "Hôm nay"),
    ("last_7", "7 ngày gần đây"),
    ("this_month", "Tháng này"),
    ("last_month", "Tháng trước"),
    ("custom", "Thời gian tùy chỉnh"),
)
STAFF_INVOICE_PAYMENT_FILTERS = (
    ("", "Tất cả phương thức"),
    ("COD", "COD"),
    ("QR", "QR CODE"),
)
STAFF_INVOICE_AMOUNT_PRESETS = (
    ("all", "Tất cả giá trị"),
    ("under_500k", "Dưới 500.000đ"),
    ("from_500k", "500.000đ đến dưới 1.000.000đ"),
    ("from_1m", "1.000.000đ đến dưới 2.000.000đ"),
    ("from_2m", "2.000.000đ đến dưới 5.000.000đ"),
    ("from_5m", "Từ 5.000.000đ trở lên"),
    ("custom", "Tùy chỉnh"),
)
# [GD] UI quản lý HĐ: nhãn/khoảng tiền theo mock (khác một phần UC-27).
STAFF_INVOICE_UI_AMOUNT_PRESETS = (
    ("all", "Tất cả tổng tiền"),
    ("under_500k", "Dưới 500.000 đ"),
    ("from_500k", "Từ 500.000 đến dưới 1.000.000 đ"),
    ("from_1m_to_2m", "Từ 1.000.000 đến 2.000.000 đ"),
    ("over_2m", "Trên 2.000.000 đ"),
    ("custom", "Tổng tiền tùy chỉnh"),
)
STAFF_INVOICE_SORT_OPTIONS = (
    ("issued_desc", "Ngày xuất mới nhất"),
    ("issued_asc", "Ngày xuất cũ nhất"),
    ("total_asc", "Tổng tiền tăng dần"),
    ("total_desc", "Tổng tiền giảm dần"),
)
# (combo_code, payment_method|None, payment_status|None, label, group)
STAFF_PAYMENT_COMBOS = (
    ("all", None, None, "Tất cả thanh toán", "Chung"),
    ("unpaid", None, "UNPAID", "Tất cả đơn chưa thanh toán", "Chung"),
    ("paid", None, "PAID", "Tất cả đơn đã thanh toán", "Chung"),
    ("cod", "COD", None, "Tất cả COD", "COD"),
    ("cod_unpaid", "COD", "UNPAID", "COD – Chưa thanh toán", "COD"),
    ("cod_paid", "COD", "PAID", "COD – Đã thanh toán", "COD"),
    ("qr", "QR", None, "Tất cả QR CODE", "QR CODE"),
    ("qr_unpaid", "QR", "UNPAID", "QR CODE – Chưa thanh toán", "QR CODE"),
    ("qr_paid", "QR", "PAID", "QR CODE – Đã thanh toán", "QR CODE"),
)
_HCM = ZoneInfo("Asia/Ho_Chi_Minh")
_PAYMENT_LABELS = {"COD": "COD", "QR": "QR CODE"}
_HISTORY_SOURCE_LABELS = {
    "CUSTOMER": "Khách hàng",
    "EMPLOYEE": "Nhân viên",
    "SYSTEM": "Hệ thống",
    "SHIPPING_SIMULATOR": "Đơn vị vận chuyển",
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
    "CANCELLED": "Đã hủy",
}

_LIST_TAB_STATUSES = {
    "PENDING": ("PENDING",),
    "PROCESSING": ("CONFIRMED", "AWAITING_PICKUP"),
    "SHIPPING": ("SHIPPING",),
    "DELIVERED": ("DELIVERED",),
    "CANCELLED": ("CANCELLED",),
}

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


async def preview_checkout(session_factory, account_key):
    async with session_factory() as db:
        return await get_checkout_items(db, account_key)


def _new_order_code() -> str:
    return "".join(secrets.choice(_CROCKFORD) for _ in range(8))


def _profile_ready(profile: dict | None) -> bool:
    if not profile:
        return False
    return all(str(profile.get(field, "")).strip() for field in ("name", "phone", "house_number", "ward", "city"))


async def build_checkout_quote(session_factory, account_key, *, voucher_code: str | None = None):
    code = (voucher_code or "").strip() or None
    async with session_factory() as db:
        # Đặt tên key `lines` (không dùng `items`) — Jinja `quote.items` sẽ trúng method dict.items.
        lines = await get_checkout_items(db, account_key)
        profile = await identity_service.account_checkout_profile(db, account_key)
        sellable_lines = [item for item in lines if item["sellable"]]
        subtotal = sum(item["line_total"] for item in sellable_lines)
        discount = (
            await promotion_service.quote_order_discount(db, subtotal, voucher_code=code)
            if sellable_lines
            else {
                "selected_discount": 0,
                "selected_source": "NONE",
                "selected_promotion_label": "Không có ưu đãi đơn hàng",
                "notice": None,
            }
        )
    shipping_fee = int(STORE_SHIPPING_FEE)
    discount_amount = int(discount.get("selected_discount") or 0)
    return {
        "lines": lines,
        "item_count": sum(item["quantity"] for item in sellable_lines),
        "subtotal": subtotal,
        "shipping_fee": shipping_fee,
        "discount_amount": discount_amount,
        "selected_source": discount["selected_source"],
        "discount_label": discount.get("selected_promotion_label"),
        "discount_notice": discount.get("notice"),
        "voucher_code": code or "",
        "total_price": subtotal - discount_amount + shipping_fee,
        "profile": profile,
        "profile_ready": _profile_ready(profile),
        "cart_empty": len(lines) == 0,
    }


async def preview_cart_discount(session_factory, account_key, *, voucher_code: str | None = None):
    """Preview UC-31 cho giỏ / checkout mà không tạo đơn."""
    return await build_checkout_quote(session_factory, account_key, voucher_code=voucher_code)


async def _place_order(
    session_factory, *, account_key, payment_name: str, shipping: dict,
    voucher_code: str | None = None, previous_quote: dict | None = None,
):
    required = ("name", "phone", "house_number", "ward", "city")
    if any(not str(shipping.get(field, "")).strip() for field in required):
        raise MissingShippingInfoError("Vui lòng cập nhật đủ địa chỉ giao hàng trên hồ sơ.")
    code = (voucher_code or "").strip() or None

    async with session_factory() as db, transaction(db):
        quantities = await shopping_service.list_cart_variant_quantities(db, account_key, for_update=True)
        if not quantities:
            raise EmptyCartError("Giỏ hàng trống.")

        variants = await get_cart_variants(db, quantities)
        stock = await inventory_service.lock_stock_for_order(db, quantities)
        product_promotions = await promotion_service.product_promotions_for_products(
            db, {variant.variant_product_key for variant in variants.values() if variant.sellable},
        )
        lines = []
        product_lines = []
        subtotal = 0
        for variant_key, quantity in quantities.items():
            variant = variants.get(variant_key)
            if variant is None or not variant.sellable:
                raise InsufficientStockError("Có sản phẩm không còn bán.")
            available = stock.get(variant_key, 0)
            if quantity > available:
                raise InsufficientStockError(f"Không đủ tồn cho {variant.product_name}.")
            unit_price = int(variant.variant_sell_price or 0)
            cost_price = int(await inventory_service.get_cost_price(db, variant_key) or 0)
            product_promotion = product_promotions.get(variant.variant_product_key)
            product_promotion_key = None
            sale_price = unit_price
            if product_promotion is not None:
                product_promotion_key = product_promotion["promotion_key"]
                percentage = product_promotion["discount_percentage"]
                sale_price = discounted_price(unit_price, percentage)
                product_lines.append((unit_price, quantity, percentage))
            lines.append((variant_key, quantity, unit_price, cost_price, product_promotion_key))
            subtotal += sale_price * quantity

        valid_previous_quote = (
            previous_quote is not None
            and type(previous_quote.get("subtotal")) is int
            and type(previous_quote.get("selected_discount")) is int
            and previous_quote.get("selected_source") in ("NONE", "ORDER", "CODE")
        )
        discount = await promotion_service.confirm_order_discount(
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
        discount_amount = int(discount.get("selected_discount") or 0)
        shipping_fee = int(STORE_SHIPPING_FEE)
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
        if selected_promotion_key and not await promotion_service.consume_promotion(db, selected_promotion_key):
            raise DiscountChangedError(
                "Khuyến mãi vừa hết lượt hoặc không còn hiệu lực. Vui lòng xác nhận lại tổng thanh toán."
            )

        for variant_key, quantity, *_ in lines:
            try:
                await inventory_service.deduct_stock(db, variant_key, quantity)
            except ValueError as exc:
                raise InsufficientStockError(str(exc)) from exc

        order = await repository.create_customer_order(
            db,
            order_code=order_code,
            account_key=account_key,
            payment_key=payment_key,
            shipping={k: str(shipping[k]).strip() for k in required},
            shipping_fee=shipping_fee,
            total_price=total_price,
            discount_amount=discount_amount,
            order_promotion_key=order_promo_key,
            code_promotion_key=code_promo_key,
        )
        for variant_key, quantity, unit_price, cost_price, product_promotion_key in lines:
            await repository.add_order_detail(
                db,
                order_key=order["order_key"],
                variant_key=variant_key,
                quantity=quantity,
                unit_price=unit_price,
                cost_price=cost_price,
                product_promotion_key=product_promotion_key,
            )
        await repository.add_status_history(
            db,
            order_key=order["order_key"],
            to_value="PENDING",
            source="CUSTOMER",
            changed_by=account_key,
        )
        await shopping_service.remove_ordered_variants(
            db, account_key, [variant_key for variant_key, *_ in lines]
        )
        return order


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


async def list_customer_orders(session_factory, account_key, *, status: str | None = None):
    statuses = _LIST_TAB_STATUSES.get(status) if status else None
    async with session_factory() as db:
        rows = await repository.list_orders_for_account(
            db, account_key, statuses=statuses
        )
        raw_counts = await repository.count_orders_for_account(db, account_key)
        line_map = await repository.order_line_summaries_for_account(db, account_key)
        variant_keys = [vk for lines in line_map.values() for vk, _qty in lines]
        variants = await get_cart_variants(db, variant_keys) if variant_keys else {}
    counts = {
        tab: sum(int(raw_counts.get(code, 0)) for code in codes)
        for tab, codes in _LIST_TAB_STATUSES.items()
    }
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
            "created_label": row["order_created_date"].astimezone(tz).strftime("%d/%m/%Y %H:%M"),
            "created_iso": row["order_created_date"].astimezone(tz).date().isoformat(),
            "total_label": f'{int(row["order_total_price"]):,}'.replace(",", ".") + "₫",
            "item_count": item_count,
            "names_label": ", ".join(names[:2]) + ("…" if len(names) > 2 else ""),
            "search_text": " ".join(
                [code, *names]
            ).lower(),
            "thumbs": thumbs,
            "extra_thumbs": max(0, len(lines) - len(thumbs)),
        })
    return {
        "orders": orders,
        "counts": counts,
        "total_count": sum(raw_counts.values()),
    }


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
        )
        promotion_keys = {
            row["order_detail_product_promotion_key"] for row in details
            if row["order_detail_product_promotion_key"] is not None
        }
        promotion_percentages = {
            key: await promotion_service.product_promotion_discount(db, key)
            for key in promotion_keys
        }
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    lines = []
    subtotal = 0
    for row in details:
        variant = variants.get(row["order_detail_variant_key"])
        original_unit_price = int(row["order_detail_unit_price"])
        percentage = promotion_percentages.get(row["order_detail_product_promotion_key"])
        unit = discounted_price(original_unit_price, percentage) if percentage is not None else original_unit_price
        qty = int(row["order_detail_quantity"])
        line_total = unit * qty
        subtotal += line_total
        lines.append({
            "name": variant.product_name if variant else "Sản phẩm",
            "size": variant.size_name if variant else "",
            "quantity": qty,
            "original_unit_price": original_unit_price,
            "unit_price": unit,
            "line_total": line_total,
            "image_url": getattr(variant, "image_url", None) if variant else None,
        })
    status_times = {}
    for row in history_rows:
        to_value = row["order_status_history_to_value"]
        mapped = "CONFIRMED" if to_value == "AWAITING_PICKUP" else to_value
        status_times[mapped] = row["order_status_history_changed_time"].astimezone(tz)
    if "PENDING" not in status_times:
        status_times["PENDING"] = order["order_created_date"].astimezone(tz)
    status = order["order_status"]
    cur_idx = _TIMELINE_INDEX.get(status, -1)
    timeline = []
    for idx, (step_code, label) in enumerate(_TIMELINE_STEPS):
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
    show_qr = payment_name == "QR" and unpaid and status not in ("CANCELLED", "DELIVERED")
    transfer = f"SOBIE{order['order_code']}"
    deadline = order["order_created_date"] + timedelta(hours=24)
    if payment_name == "COD":
        payment_label = "Thanh toán khi nhận hàng (COD)"
        payment_note = f"Bạn sẽ thanh toán {total:,}".replace(",", ".") + "₫ khi nhận hàng."
    else:
        payment_label = "Chuyển khoản QR"
        payment_note = (
            f"Thanh toán trước {deadline.astimezone(tz).strftime('%d/%m/%Y %H:%M')}."
            if show_qr
            else ("Đã nhận chuyển khoản." if not unpaid else "Chờ xác nhận chuyển khoản.")
        )
    return {
        **order,
        "status_label": LIST_STATUS_LABELS.get(status, status),
        "created_label": order["order_created_date"].astimezone(tz).strftime("%d/%m/%Y lúc %H:%M"),
        "total_label": f"{total:,}".replace(",", ".") + "₫",
        "subtotal": subtotal,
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
        "payment_status_label": (
            "Đã thanh toán" if order["order_payment_status"] == "PAID" else "Chưa thanh toán"
        ),
    }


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


async def update_shipping_status(db, order_code: str, action: str) -> str:
    transitions = {
        "received": ("AWAITING_PICKUP", "SHIPPING"),
        "delivered": ("SHIPPING", "DELIVERED"),
        "failed": ("SHIPPING", "DELIVERY_FAILED"),
    }
    if action not in transitions:
        raise ValueError("Thao tác giao hàng không hợp lệ.")
    old_status, new_status = transitions[action]
    async with transaction(db):
        order = await repository.shipping_order_for_update(db, order_code.strip().upper())
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        if order["order_status"] != old_status:
            raise ValueError(
                f"Đơn đang ở trạng thái {ORDER_STATUS_LABELS[order['order_status']]}; không thể thực hiện thao tác này."
            )
        lines = await repository.order_lines_for_delivery(db, order["order_key"])
        if new_status == "DELIVERY_FAILED":
            await inventory_service.restore_failed_delivery_stock(
                db, [(line["order_detail_variant_key"], line["order_detail_quantity"]) for line in lines]
            )
        if new_status == "DELIVERED":
            variants = await catalog_service.invoice_variant_details(
                db, [line["order_detail_variant_key"] for line in lines]
            )
            items = []
            product_discount = 0
            subtotal = 0
            for line in lines:
                variant = variants.get(line["order_detail_variant_key"], {})
                original = int(line["order_detail_unit_price"])
                quantity = line["order_detail_quantity"]
                promo_key = line["order_detail_product_promotion_key"]
                percentage = await promotion_service.product_promotion_discount(db, promo_key) if promo_key else None
                sale_price = discounted_price(original, percentage) if percentage is not None else original
                line_discount = (original - sale_price) * quantity
                subtotal += original * quantity
                product_discount += line_discount
                items.append({
                    "product_name": variant.get("product_name", "Sản phẩm"),
                    "variant_id": variant.get("variant_id"),
                    "color": variant.get("color_name"),
                    "size": variant.get("size_name"),
                    "image_url": variant.get("image_url") or None,
                    "unit_price": original,
                    "discounted_unit_price": sale_price,
                    "quantity": quantity,
                    "discount_amount": line_discount,
                })
            # UC-26: COD ghi nhận Đã thanh toán khi giao thành công (độc lập lỗi xuất HĐ).
            payment_status = (
                "PAID"
                if order["payment_name"] == "COD" or order["order_payment_status"] == "PAID"
                else order["order_payment_status"]
            )
            snapshot = {
                "order_code": order["order_code"],
                "created_at": datetime.now(UTC).isoformat(),
                "items": items,
                "subtotal": subtotal,
                "product_discount": product_discount,
                "order_discount": int(order["order_discount_amount"]),
                "shipping_fee": int(order["order_shipping_fee"]),
                "total_payment": int(order["order_total_price"]),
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
                "payment_status": payment_status,
            }
            await repository.create_delivery_invoice(db, order, snapshot)
        await repository.update_shipping_status(db, order["order_key"], old_status, new_status)
    return ORDER_STATUS_LABELS[new_status]


# UC-40 Bàn giao đơn cho vận chuyển — Main 3–5; E1, E2 (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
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
        label = STAFF_ORDER_STATUS_LABELS.get(current_status, current_status)
        raise ValueError(
            f"Đơn đang ở trạng thái «{label}»; chỉ bàn giao được khi đơn «Đã xác nhận»."
        )


async def list_confirmed_orders(db):
    async with transaction(db):
        rows = await repository.confirmed_orders(db)
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    return [{**row, "order_created_date": row["order_created_date"].astimezone(tz)} for row in rows]


class CancelReasonError(ValueError):
    """Lý do hủy của Nhân viên không hợp lệ (UC-22 E3)."""


def _vnd(amount) -> str:
    return f"{int(amount):,}".replace(",", ".") + " đ"


def _clean_cancel_reason(reason: str | None) -> str:
    try:
        return parse_cancel_reason(reason)
    except ValueError as exc:
        raise CancelReasonError(str(exc)) from exc


def _staff_now() -> datetime:
    return datetime.now(_HCM)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=_HCM)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def _staff_time_bounds(preset: str, date_from: date | None, date_to: date | None, now: datetime):
    """Khoảng [start, end) theo Asia/Ho_Chi_Minh. end là 00:00 ngày sau ngày kết thúc."""
    today = now.astimezone(_HCM).date()
    if preset == "all":
        return None, None
    if preset == "today":
        return _day_start(today), _day_start(today + timedelta(days=1))
    if preset == "last_7":
        return _day_start(today - timedelta(days=6)), _day_start(today + timedelta(days=1))
    if preset == "last_30":
        return _day_start(today - timedelta(days=29)), _day_start(today + timedelta(days=1))
    if preset == "last_90":
        return _day_start(today - timedelta(days=89)), _day_start(today + timedelta(days=1))
    if preset == "this_month":
        first = today.replace(day=1)
        return _day_start(first), _day_start(_next_month(first))
    if preset == "last_month":
        first_this = today.replace(day=1)
        last_of_prev = first_this - timedelta(days=1)
        return _day_start(last_of_prev.replace(day=1)), _day_start(first_this)
    if preset == "custom":
        if date_from is None or date_to is None:
            raise ValueError("Chọn đủ Từ ngày và Đến ngày.")
        if date_from > today or date_to > today:
            raise ValueError("Không được chọn ngày trong tương lai.")
        if date_from > date_to:
            raise ValueError("Từ ngày không được lớn hơn Đến ngày.")
        return _day_start(date_from), _day_start(date_to + timedelta(days=1))
    raise ValueError("Khoảng thời gian không hợp lệ.")


def _payment_combo_code(payment_method: str | None, payment_status: str | None) -> str:
    method = (payment_method or "").strip() or None
    status = (payment_status or "").strip() or None
    for code, mapped_method, mapped_status, _label, _group in STAFF_PAYMENT_COMBOS:
        if mapped_method == method and mapped_status == status:
            return code
    return "all"


def _pager_pages(page: int, page_count: int) -> list[int | None]:
    """Danh sách số trang; None = dấu … giữa các nhóm."""
    if page_count <= 0:
        return []
    if page_count <= 7:
        return list(range(1, page_count + 1))
    window = {1, page_count, page, page - 1, page + 1, page - 2, page + 2}
    ordered = sorted(p for p in window if 1 <= p <= page_count)
    items: list[int | None] = []
    prev = None
    for num in ordered:
        if prev is not None and num > prev + 1:
            items.append(None)
        items.append(num)
        prev = num
    return items


def _filter_query(filters: dict, page: int | None = None) -> str:
    items: list[tuple[str, str]] = []
    if filters.get("status"):
        items.append(("status", filters["status"]))
    if filters.get("payment_method"):
        items.append(("payment_method", filters["payment_method"]))
    # UC-23 v14: không đưa payment_status vào query thanh lọc đơn.
    if filters.get("preset") and filters["preset"] != "all":
        items.append(("preset", filters["preset"]))
    if filters.get("date_from"):
        items.append(("date_from", filters["date_from"]))
    if filters.get("date_to"):
        items.append(("date_to", filters["date_to"]))
    if filters.get("amount_preset") and filters["amount_preset"] != "all":
        items.append(("amount_preset", filters["amount_preset"]))
    if filters.get("amount_from") not in (None, ""):
        items.append(("amount_from", str(filters["amount_from"])))
    if filters.get("amount_to") not in (None, ""):
        items.append(("amount_to", str(filters["amount_to"])))
    if filters.get("q"):
        items.append(("q", filters["q"]))
    if page and page > 1:
        items.append(("page", str(page)))
    return urlencode(items)


def _invoice_filter_query(filters: dict, page: int | None = None, selected: str | None = None) -> str:
    items: list[tuple[str, str]] = [("view", "invoices")]
    if filters.get("payment"):
        items.append(("payment", filters["payment"]))
    if filters.get("preset") and filters["preset"] != "all":
        items.append(("preset", filters["preset"]))
    if filters.get("date_from"):
        items.append(("date_from", filters["date_from"]))
    if filters.get("date_to"):
        items.append(("date_to", filters["date_to"]))
    if filters.get("amount_preset") and filters["amount_preset"] != "all":
        items.append(("amount_preset", filters["amount_preset"]))
    if filters.get("amount_from") not in (None, ""):
        items.append(("amount_from", str(filters["amount_from"])))
    if filters.get("amount_to") not in (None, ""):
        items.append(("amount_to", str(filters["amount_to"])))
    if filters.get("q"):
        items.append(("q", filters["q"]))
    if filters.get("sort") and filters["sort"] != "issued_desc":
        items.append(("sort", filters["sort"]))
    if page and page > 1:
        items.append(("page", str(page)))
    if selected:
        items.append(("selected", selected))
    return urlencode(items)


def _invoice_amount_bounds(preset: str, amount_from: int | None, amount_to: int | None):
    """Trả (min inclusive, max, max_exclusive). max None = không chặn trên."""
    if preset == "all" or not preset:
        return None, None, False
    if preset == "under_500k":
        return None, 500_000, True
    if preset == "from_500k":
        return 500_000, 1_000_000, True
    if preset == "from_1m":
        return 1_000_000, 2_000_000, True
    if preset == "from_1m_to_2m":
        return 1_000_000, 2_000_000, False
    if preset == "from_2m":
        return 2_000_000, 5_000_000, True
    if preset == "from_5m":
        return 5_000_000, None, False
    if preset == "over_2m":
        return 2_000_001, None, False
    if preset == "custom":
        if amount_from is None or amount_to is None:
            raise ValueError("Chọn đủ Giá trị từ và Giá trị đến.")
        if amount_from < 0 or amount_to < 0:
            raise ValueError("Giá trị không được là số âm.")
        if amount_from > amount_to:
            raise ValueError("Giá trị từ không được lớn hơn giá trị đến.")
        return amount_from, amount_to, False
    raise ValueError("Khoảng giá trị không hợp lệ.")


def _payment_label(name: str) -> str:
    return _PAYMENT_LABELS.get(name, name)


def _payment_status_label(status: str) -> str:
    return "Đã thanh toán" if status == "PAID" else "Chưa thanh toán"


def _snapshot(value) -> dict:
    if isinstance(value, str):
        value = json.loads(value)
    return value if isinstance(value, dict) else {}


def _address_from_parts(parts) -> str:
    if isinstance(parts, dict):
        return ", ".join(
            filter(
                None,
                [
                    parts.get("house_number"),
                    parts.get("ward"),
                    parts.get("city"),
                    parts.get("country"),
                ],
            )
        )
    return str(parts or "").strip()


def _normalize_invoice_snapshot(raw) -> dict:
    """Chuẩn hóa snapshot UC-26 và snapshot seed cũ (phẳng) về cùng shape đọc."""
    snapshot = _snapshot(raw)
    customer = snapshot.get("customer")
    if not isinstance(customer, dict):
        customer = {}
    if not customer:
        customer = {
            "name": snapshot.get("customer_name") or "",
            "phone": snapshot.get("customer_phone_number") or snapshot.get("customer_phone") or "",
            "email": snapshot.get("customer_email") or "",
            "address": _address_from_parts(snapshot.get("shipping_address")),
        }
    elif not customer.get("address") and snapshot.get("shipping_address") is not None:
        customer = {**customer, "address": _address_from_parts(snapshot.get("shipping_address"))}

    items = []
    product_discount = 0
    subtotal = 0
    for item in snapshot.get("items") or []:
        if not isinstance(item, dict):
            continue
        quantity = int(item.get("quantity") or 0)
        unit_price = int(item.get("unit_price") or 0)
        discounted = item.get("discounted_unit_price")
        sale_price = int(discounted) if discounted is not None else unit_price
        line_discount = item.get("discount_amount")
        if line_discount is None:
            line_discount = (unit_price - sale_price) * quantity
        else:
            line_discount = int(line_discount)
        subtotal += unit_price * quantity
        product_discount += line_discount
        image_url = item.get("image_url") or item.get("gallery_url") or ""
        items.append({
            "product_name": item.get("product_name") or "Sản phẩm",
            "size": item.get("size") or "",
            "color": item.get("color") or "",
            "image_url": str(image_url).strip() if image_url else "",
            "quantity": quantity,
            "unit_price": unit_price,
            "discounted_unit_price": sale_price,
            "discount_amount": line_discount,
        })

    if snapshot.get("subtotal") is not None:
        subtotal = int(snapshot["subtotal"])
    if snapshot.get("product_discount") is not None:
        product_discount = int(snapshot["product_discount"])

    order_discount = snapshot.get("order_discount")
    if order_discount is None:
        order_discount = snapshot.get("discount_amount") or 0
    total_payment = snapshot.get("total_payment")
    if total_payment is None:
        total_payment = snapshot.get("total_price") or 0

    payment_status = (snapshot.get("payment_status") or "").strip().upper()
    if payment_status not in {"PAID", "UNPAID"}:
        payment_status = ""

    return {
        "items": items,
        "subtotal": subtotal,
        "product_discount": product_discount,
        "order_discount": int(order_discount or 0),
        "shipping_fee": int(snapshot.get("shipping_fee") or 0),
        "total_payment": int(total_payment or 0),
        "customer": {
            "name": customer.get("name") or "",
            "phone": customer.get("phone") or "",
            "email": customer.get("email") or "",
            "address": customer.get("address") or "",
        },
        "payment_method": snapshot.get("payment_method") or "",
        "payment_status": payment_status,
    }


def _staff_actions(status: str) -> dict[str, bool]:
    return {
        "can_confirm": status == "PENDING",
        "can_cancel": status in STAFF_CANCELLABLE,
        "can_handoff": status == "CONFIRMED",
        "can_view_invoice": status == "DELIVERED",
    }


# UC-23 Xác nhận đơn hàng — Main 1–12; 2a; AC-17, AC-22–AC-24
async def list_staff_orders(
    db, *, status: str | None = None, preset: str = "all",
    date_from: date | None = None, date_to: date | None = None,
    q: str = "", page: int = 1,
    amount_preset: str = "all", amount_from: int | None = None, amount_to: int | None = None,
    payment_method: str | None = None, payment_status: str | None = None,
):
    if status is not None and status not in STAFF_ORDER_STATUS_LABELS:
        raise ValueError("Trạng thái đơn không hợp lệ.")
    method = (payment_method or "").strip() or None
    pay_status = (payment_status or "").strip() or None
    if method and method not in {"COD", "QR"}:
        raise ValueError("Phương thức thanh toán không hợp lệ.")
    if pay_status and pay_status not in {"UNPAID", "PAID"}:
        raise ValueError("Trạng thái thanh toán không hợp lệ.")
    time_preset = preset or "all"
    money_preset = amount_preset or "all"
    use_dates = (date_from, date_to) if time_preset == "custom" else (None, None)
    use_amounts = (amount_from, amount_to) if money_preset == "custom" else (None, None)
    created_from, created_to = _staff_time_bounds(time_preset, use_dates[0], use_dates[1], _staff_now())
    amount_min, amount_max, amount_max_exclusive = _invoice_amount_bounds(
        money_preset, use_amounts[0], use_amounts[1],
    )
    page_no = page if page and page > 0 else 1
    keyword = (q or "").strip()
    async with transaction(db):
        total = await repository.count_staff_orders(
            db, status=status, created_from=created_from, created_to=created_to, q=keyword,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
            payment_method=method, payment_status=pay_status,
        )
        rows = await repository.list_staff_orders(
            db, status=status, created_from=created_from, created_to=created_to, q=keyword,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
            payment_method=method, payment_status=pay_status,
            limit=STAFF_PAGE_SIZE, offset=(page_no - 1) * STAFF_PAGE_SIZE,
        )
    orders = []
    for row in rows:
        created = row["order_created_date"].astimezone(_HCM)
        status_code = row["order_status"]
        actions = _staff_actions(status_code)
        orders.append({
            "order_code": row["order_code"],
            "customer_name": row["order_customer_name"],
            "phone": row["order_customer_phone_number"],
            "created_label": created.strftime("%d/%m/%Y %H:%M"),
            "created_date_label": created.strftime("%d/%m/%Y"),
            "created_time_label": created.strftime("%H:%M"),
            "total": int(row["order_total_price"]),
            "total_label": _vnd(row["order_total_price"]),
            "payment_name": row["payment_name"],
            "payment_label": _payment_label(row["payment_name"]),
            "order_status": status_code,
            "status_label": STAFF_ORDER_STATUS_LABELS.get(status_code, status_code),
            "order_payment_status": row["order_payment_status"],
            "payment_status_label": _payment_status_label(row["order_payment_status"]),
            "paid_qr": row["payment_name"] == "QR" and row["order_payment_status"] == "PAID",
            "can_confirm": actions["can_confirm"],
            "can_cancel": actions["can_cancel"],
        })
    filters = {
        "status": status or "",
        "payment_method": method or "",
        "preset": time_preset,
        "date_from": use_dates[0].isoformat() if use_dates[0] else "",
        "date_to": use_dates[1].isoformat() if use_dates[1] else "",
        "q": keyword,
        "amount_preset": money_preset,
        "amount_from": "" if use_amounts[0] is None else str(use_amounts[0]),
        "amount_to": "" if use_amounts[1] is None else str(use_amounts[1]),
    }
    page_count = max(1, (total + STAFF_PAGE_SIZE - 1) // STAFF_PAGE_SIZE) if total else 1
    pager_items = []
    for num in _pager_pages(page_no, page_count):
        if num is None:
            pager_items.append({"ellipsis": True, "page": None, "query": None})
        else:
            pager_items.append({
                "ellipsis": False,
                "page": num,
                "query": _filter_query(filters, num),
            })
    range_from = ((page_no - 1) * STAFF_PAGE_SIZE + 1) if total else 0
    range_to = min(page_no * STAFF_PAGE_SIZE, total) if total else 0
    return {
        "orders": orders,
        "total": total,
        "page": page_no,
        "page_size": STAFF_PAGE_SIZE,
        "page_count": page_count,
        "range_from": range_from,
        "range_to": range_to,
        "pager_items": pager_items,
        "filters": filters,
        "statuses": tuple(STAFF_ORDER_STATUS_LABELS.items()),
        "presets": STAFF_TIME_PRESETS,
        "amount_presets": STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": STAFF_PAYMENT_COMBOS,
        "today_hcm": _staff_now().date().isoformat(),
        "prev_query": _filter_query(filters, page_no - 1) if page_no > 1 else None,
        "next_query": _filter_query(filters, page_no + 1) if page_no < page_count else None,
    }


# UC-23 Xác nhận đơn hàng — Main 6; UC-22 Main 1; UC-27 E2; UC-40 Main 2 (specs/use-cases/ordering/UC-23-confirm-order.md)
async def get_staff_order(db, order_code: str):
    code = order_code.strip().upper()
    async with transaction(db):
        order = await repository.get_order_by_code(db, code)
        if order is None:
            return None
        details = await repository.list_order_details(db, order["order_key"])
        history_rows = await repository.list_status_history(db, order["order_key"])
        variant_keys = [row["order_detail_variant_key"] for row in details]
        variants = await catalog_service.invoice_variant_details(db, variant_keys) if variant_keys else {}
        percentages = {}
        for row in details:
            promo_key = row["order_detail_product_promotion_key"]
            if promo_key is not None and promo_key not in percentages:
                percentages[promo_key] = await promotion_service.product_promotion_discount(db, promo_key)
        email = await identity_service.account_email(db, order["order_account_key"])
        invoice = await repository.get_invoice_by_order_code(db, code)
    lines = []
    subtotal = 0
    for row in details:
        variant = variants.get(row["order_detail_variant_key"], {})
        original = int(row["order_detail_unit_price"])
        percentage = percentages.get(row["order_detail_product_promotion_key"])
        unit = discounted_price(original, percentage) if isinstance(percentage, Decimal) else original
        quantity = int(row["order_detail_quantity"])
        line_total = unit * quantity
        subtotal += line_total
        color = (variant.get("color_name") or "").strip()
        size = (variant.get("size_name") or "").strip()
        line_discount = max(0, (original - unit) * quantity)
        lines.append({
            "name": variant.get("product_name") or "Sản phẩm",
            "product_id": variant.get("product_id"),
            "color": color,
            "size": size,
            "variant_label": " / ".join(part for part in (color, size) if part) or "—",
            "image_url": variant.get("image_url") or variant.get("gallery_url"),
            "quantity": quantity,
            "unit_price": unit,
            "original_unit_price": original,
            "line_discount": line_discount,
            "line_total": line_total,
        })
    history = []
    for row in history_rows:
        changed = row["order_status_history_changed_time"].astimezone(_HCM)
        from_value = row["order_status_history_from_value"]
        to_value = row["order_status_history_to_value"]
        note = (row.get("order_status_history_note") or "").strip()
        history.append({
            "from_label": STAFF_ORDER_STATUS_LABELS.get(from_value, "—") if from_value else "—",
            "to_label": STAFF_ORDER_STATUS_LABELS.get(to_value, to_value),
            "source_label": _HISTORY_SOURCE_LABELS.get(
                row["order_status_history_source"], row["order_status_history_source"],
            ),
            "time_label": changed.strftime("%d/%m/%Y %H:%M"),
            "note": note,
        })
    status = order["order_status"]
    discount = int(order["order_discount_amount"] or 0)
    shipping_fee = int(order["order_shipping_fee"])
    total = int(order["order_total_price"])
    address = ", ".join(filter(None, [
        order["order_customer_house_number"],
        order["order_customer_ward"],
        order["order_customer_city"],
    ]))
    actions = _staff_actions(status)
    return {
        "order_code": order["order_code"],
        "order_status": status,
        "status_label": STAFF_ORDER_STATUS_LABELS.get(status, status),
        "payment_name": order["payment_name"],
        "payment_label": _payment_label(order["payment_name"]),
        "order_payment_status": order["order_payment_status"],
        "payment_status_label": _payment_status_label(order["order_payment_status"]),
        "customer_name": order["order_customer_name"],
        "phone": order["order_customer_phone_number"],
        "email": email,
        "address": address,
        "created_label": order["order_created_date"].astimezone(_HCM).strftime("%d/%m/%Y %H:%M"),
        "lines": lines,
        "line_count": len(lines),
        "history": history,
        "subtotal": subtotal,
        "discount_amount": discount,
        "shipping_fee": shipping_fee,
        "total": total,
        "has_invoice": invoice is not None,
        "invoice_id": invoice["invoice_id"] if invoice else None,
        "paid_qr": order["payment_name"] == "QR" and order["order_payment_status"] == "PAID",
        **actions,
    }


# UC-23 Xác nhận đơn hàng — Main 7–9; E1, E2, E3 (specs/use-cases/ordering/UC-23-confirm-order.md)
async def confirm_order(db, order_code: str, employee_key):
    code = order_code.strip().upper()
    async with transaction(db):
        order = await repository.get_order_by_code(db, code, for_update=True)
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        status = order["order_status"]
        if status != "PENDING":
            label = STAFF_ORDER_STATUS_LABELS.get(status, status)
            raise ValueError(f"Đơn đang ở trạng thái «{label}».")
        if order["payment_name"] == "QR" and order["order_payment_status"] != "PAID":
            raise ValueError("Đơn chưa được thanh toán")
        updated = await repository.confirm_order(db, order["order_key"])
        if updated != 1:
            raise RuntimeError("Xác nhận không thành công.")
        await repository.add_status_history(
            db, order_key=order["order_key"], from_value="PENDING", to_value="CONFIRMED",
            source="EMPLOYEE", changed_by=employee_key,
        )
    return "CONFIRMED"


# UC-22 Hủy đơn hàng — Main 4–5; 2a; E2, E3, E5, E6 (specs/use-cases/ordering/UC-22-cancel-order.md)
async def cancel_order_by_staff(db, order_code: str, employee_key, reason: str):
    cleaned = _clean_cancel_reason(reason)
    code = order_code.strip().upper()
    async with transaction(db):
        order = await repository.get_order_by_code(db, code, for_update=True)
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        status = order["order_status"]
        if status not in STAFF_CANCELLABLE:
            label = STAFF_ORDER_STATUS_LABELS.get(status, status)
            raise ValueError(f"Đơn đang ở trạng thái «{label}»; không thể hủy.")
        lines = await repository.order_lines_for_delivery(db, order["order_key"])
        updated = await repository.cancel_order(db, order["order_key"], status)
        if updated != 1:
            raise RuntimeError("Hủy đơn không thành công.")
        await inventory_service.restore_failed_delivery_stock(
            db, [(line["order_detail_variant_key"], line["order_detail_quantity"]) for line in lines],
        )
        for promo_key in (order.get("order_order_promotion_key"), order.get("order_code_promotion_key")):
            if promo_key is not None:
                await promotion_service.refund_promotion(db, promo_key)
        await repository.add_status_history(
            db, order_key=order["order_key"], from_value=status, to_value="CANCELLED",
            source="EMPLOYEE", changed_by=employee_key, note=cleaned,
        )
    return "CANCELLED"


# UC-27 Xem hóa đơn — 1a; AC-3, AC-6, AC-7 (specs/use-cases/ordering/UC-27-view-invoice.md)
async def list_staff_invoices(
    db, *, q: str = "", page: int = 1, payment: str | None = None,
    preset: str = "all", date_from: date | None = None, date_to: date | None = None,
    amount_preset: str = "all", amount_from: int | None = None, amount_to: int | None = None,
    sort: str = "issued_desc", selected: str | None = None,
):
    page_no = page if page and page > 0 else 1
    keyword = (q or "").strip()
    payment_filter = (payment or "").strip() or None
    if payment_filter and payment_filter not in {"COD", "QR"}:
        raise ValueError("Phương thức thanh toán không hợp lệ.")
    sort_key = sort if sort in {code for code, _ in STAFF_INVOICE_SORT_OPTIONS} else "issued_desc"
    time_preset = preset or "all"
    money_preset = amount_preset or "all"
    use_dates = (date_from, date_to) if time_preset == "custom" else (None, None)
    use_amounts = (amount_from, amount_to) if money_preset == "custom" else (None, None)
    issued_from, issued_to = _staff_time_bounds(time_preset, use_dates[0], use_dates[1], _staff_now())
    amount_min, amount_max, amount_max_exclusive = _invoice_amount_bounds(
        money_preset, use_amounts[0], use_amounts[1],
    )
    page_size = STAFF_INVOICE_PAGE_SIZE
    async with transaction(db):
        total = await repository.count_staff_invoices(
            db, q=keyword, payment=payment_filter,
            issued_from=issued_from, issued_to=issued_to,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
        )
        rows = await repository.list_staff_invoices(
            db, q=keyword, payment=payment_filter,
            issued_from=issued_from, issued_to=issued_to,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
            sort=sort_key,
            limit=page_size, offset=(page_no - 1) * page_size,
        )
    invoices = []
    for row in rows:
        issued = row["invoice_created_date"].astimezone(_HCM)
        total_amount = int(row["invoice_total"] or 0)
        invoices.append({
            "invoice_id": row["invoice_id"],
            "order_code": row["order_code"],
            "customer_name": row["order_customer_name"],
            "phone": row["order_customer_phone_number"],
            "issued_label": issued.strftime("%d/%m/%Y %H:%M"),
            "issued_date_label": issued.strftime("%d/%m/%Y"),
            "total": total_amount,
            "total_label": _vnd(total_amount),
            "payment_name": row["payment_name"],
            "payment_label": _payment_label(row["payment_name"]),
        })
    filters = {
        "q": keyword,
        "payment": payment_filter or "",
        "preset": time_preset,
        "date_from": use_dates[0].isoformat() if use_dates[0] else "",
        "date_to": use_dates[1].isoformat() if use_dates[1] else "",
        "amount_preset": money_preset,
        "amount_from": "" if use_amounts[0] is None else str(use_amounts[0]),
        "amount_to": "" if use_amounts[1] is None else str(use_amounts[1]),
        "sort": sort_key,
    }
    page_count = max(1, (total + page_size - 1) // page_size) if total else 1
    selected_code = (selected or "").strip().upper() or None
    if selected_code and not any(item["order_code"] == selected_code for item in invoices):
        selected_code = None
    if selected_code is None and invoices:
        selected_code = invoices[0]["order_code"]
    selected_invoice = None
    if selected_code:
        try:
            selected_invoice = await get_staff_invoice(db, selected_code)
        except LookupError:
            selected_invoice = None
            selected_code = invoices[0]["order_code"] if invoices else None
            if selected_code:
                try:
                    selected_invoice = await get_staff_invoice(db, selected_code)
                except LookupError:
                    selected_invoice = None
        except Exception:
            # Không chặn danh sách nếu hydrate chi tiết lỗi (ví dụ môi trường test thiếu mock).
            selected_invoice = None
    pager_items = []
    for num in _pager_pages(page_no, page_count):
        if num is None:
            pager_items.append({"ellipsis": True})
        else:
            pager_items.append({
                "ellipsis": False,
                "page": num,
                "current": num == page_no,
                "query": _invoice_filter_query(filters, num, selected_code),
            })
    return {
        "invoices": invoices,
        "total": total,
        "page": page_no,
        "page_size": page_size,
        "page_count": page_count,
        "filters": filters,
        "presets": STAFF_INVOICE_TIME_PRESETS,
        "payments": STAFF_INVOICE_PAYMENT_FILTERS,
        "amount_presets": STAFF_INVOICE_UI_AMOUNT_PRESETS,
        "sort_options": STAFF_INVOICE_SORT_OPTIONS,
        "today_hcm": _staff_now().date().isoformat(),
        "selected": selected_code or "",
        "selected_invoice": selected_invoice,
        "pager_items": pager_items,
        "prev_query": (
            _invoice_filter_query(filters, page_no - 1, selected_code) if page_no > 1 else None
        ),
        "next_query": (
            _invoice_filter_query(filters, page_no + 1, selected_code)
            if page_no < page_count else None
        ),
        "base_query": _invoice_filter_query(filters, None, None),
    }


async def _enrich_invoice_images(db, order_code: str, items: list[dict]) -> None:
    """Bổ sung image_url thiếu từ gallery catalog (snapshot seed cũ); không đổi giá/tiền."""
    if not items or all(item.get("image_url") for item in items):
        return
    order = await repository.get_order_by_code(db, order_code)
    if order is None:
        return
    details = await repository.list_order_details(db, order["order_key"])
    variant_keys = [row["order_detail_variant_key"] for row in details]
    variants = await catalog_service.invoice_variant_details(db, variant_keys) if variant_keys else {}
    by_name_size: dict[tuple[str, str], str] = {}
    ordered_urls: list[str] = []
    for row in details:
        variant = variants.get(row["order_detail_variant_key"], {})
        url = (variant.get("image_url") or variant.get("gallery_url") or "").strip()
        ordered_urls.append(url)
        key = ((variant.get("product_name") or "").strip(), (variant.get("size_name") or "").strip())
        if url and key not in by_name_size:
            by_name_size[key] = url
    for index, item in enumerate(items):
        if item.get("image_url"):
            continue
        matched = by_name_size.get((item.get("product_name") or "", item.get("size") or ""))
        if matched:
            item["image_url"] = matched
        elif index < len(ordered_urls) and ordered_urls[index]:
            item["image_url"] = ordered_urls[index]


# UC-27 Xem hóa đơn — Main 1–4; E2 (specs/use-cases/ordering/UC-27-view-invoice.md)
async def get_staff_invoice(db, order_code: str):
    code = order_code.strip().upper()
    async with transaction(db):
        invoice = await repository.get_invoice_by_order_code(db, code)
        if invoice is None:
            status = await repository.order_status_by_code(db, code)
            if status is None:
                raise LookupError("Không tìm thấy đơn hàng.")
            raise LookupError("Đơn chưa có hóa đơn")
        snapshot = _normalize_invoice_snapshot(invoice["invoice_snapshot_json"])
        await _enrich_invoice_images(db, code, snapshot["items"])
    customer = snapshot["customer"]
    lines = [
        {
            "name": item["product_name"],
            "size": item["size"],
            "color": item["color"],
            "variant_label": " / ".join(
                part for part in (item["color"], item["size"]) if part
            ) or "",
            "image_url": item["image_url"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "discounted_unit_price": item["discounted_unit_price"],
            "line_discount": item["discount_amount"],
            "line_total": item["discounted_unit_price"] * item["quantity"],
        }
        for item in snapshot["items"]
    ]
    issued = invoice["invoice_created_date"].astimezone(_HCM)
    payment_name = snapshot["payment_method"]
    payment_status = snapshot["payment_status"]
    discount_total = int(snapshot["product_discount"] or 0) + int(snapshot["order_discount"] or 0)
    return {
        "invoice_id": invoice["invoice_id"],
        "order_code": invoice["order_code"],
        "issued_label": issued.strftime("%d/%m/%Y %H:%M"),
        "issued_display": issued.strftime("%d/%m/%Y · %H:%M"),
        "issued_date_label": issued.strftime("%d/%m/%Y"),
        "customer_name": customer["name"],
        "recipient_name": customer["name"],  # [GD] snapshot chưa tách người nhận riêng
        "phone": customer["phone"],
        "email": customer["email"],
        "address": customer["address"],
        "lines": lines,
        "subtotal": snapshot["subtotal"],
        "product_discount": snapshot["product_discount"],
        "order_discount": snapshot["order_discount"],
        "discount_total": discount_total,
        "shipping_fee": snapshot["shipping_fee"],
        "total": snapshot["total_payment"],
        "payment_name": payment_name,
        "payment_label": _payment_label(payment_name),
        "payment_status": payment_status,
        "payment_status_label": (
            _payment_status_label(payment_status) if payment_status else "—"
        ),
    }
