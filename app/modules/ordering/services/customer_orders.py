"""UC-21 theo dõi đơn hàng của khách: danh sách, chi tiết, trang đặt hàng thành công."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from app.config.settings import Config
from app.modules.catalog import facade as catalog_facade
from app.modules.catalog.facade import get_cart_variants
from app.modules.ordering import statuses as order_statuses
from app.modules.ordering.repository import orders as order_repository


# Tab lọc trang "Đơn hàng của tôi": tab gom nhiều trạng thái hoặc được UC-21 đặt tên riêng
# thì giữ chữ của tab, còn lại dùng nhãn trạng thái theo đặc tả.
LIST_TAB_LABELS = {
    "PENDING": order_statuses.ORDER_STATUS_LABELS["PENDING"],
    "PROCESSING": "Đang xử lý",
    "SHIPPING": order_statuses.ORDER_STATUS_LABELS["SHIPPING"],
    "DELIVERED": order_statuses.ORDER_STATUS_LABELS["DELIVERED"],
    "DELIVERY_FAILED": "Giao thất bại",  # UC-21 bước 1: tab "Giao thất bại".
    "CANCELLED": order_statuses.ORDER_STATUS_LABELS["CANCELLED"],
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

_TIMELINE_STEPS = (
    ("PENDING", "Đã đặt hàng"),
    ("CONFIRMED", order_statuses.ORDER_STATUS_LABELS["CONFIRMED"]),
    ("SHIPPING", order_statuses.ORDER_STATUS_LABELS["SHIPPING"]),
    ("DELIVERED", order_statuses.ORDER_STATUS_LABELS["DELIVERED"]),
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
        raw_counts = await order_repository.read_order_counts_for_account(db, account_key, **filters)
        total_count = sum(raw_counts.values())
        counts = {tab: sum(raw_counts.get(code, 0) for code in codes) for tab, codes in _LIST_TAB_STATUSES.items()}
        filtered_count = counts[status] if statuses else total_count
        pages = max(1, (filtered_count + _ORDERS_PAGE_SIZE - 1) // _ORDERS_PAGE_SIZE)
        page = min(page, pages)
        rows = await order_repository.read_orders_for_account(
            db, account_key, statuses=statuses, limit=_ORDERS_PAGE_SIZE, offset=(page - 1) * _ORDERS_PAGE_SIZE,
            **filters,
        )
        line_map = await order_repository.read_order_details_for_account(db, account_key, [row["order_code"] for row in rows])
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
            "status_label": order_statuses.ORDER_STATUS_LABELS.get(row["order_status"], row["order_status"]),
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


async def get_customer_order(session_factory, account_key, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db:
        order = await order_repository.read_a_order_for_account(db, account_key, code)
        if order is None:
            return None
        details = await order_repository.read_order_details(db, order["order_key"])
        history_rows = await order_repository.read_order_status_histories(db, order["order_key"])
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
        steps = steps[:-1] + ((status, order_statuses.ORDER_PROGRESS_FAILED_LABEL),)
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
        "status_label": order_statuses.ORDER_STATUS_LABELS.get(status, status),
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
