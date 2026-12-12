"""Portal Nhân viên: danh sách đơn, xác nhận và hóa đơn (UC-23, UC-27)."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity import facade as identity_facade
from app.modules.ordering import repository
from app.modules.ordering import service as ordering_service

logger = logging.getLogger(__name__)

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
STAFF_PAGE_SIZE = 10
STAFF_INVOICE_PAGE_SIZE = 20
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
STAFF_INVOICE_TIME_PRESETS = STAFF_TIME_PRESETS[:-1] + (("custom", "Thời gian tùy chỉnh"),)
STAFF_INVOICE_PAYMENT_FILTERS = (
    ("", "Tất cả phương thức"),
    ("COD", "COD"),
    ("QR", "Chuyển khoản QR"),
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
STAFF_INVOICE_SORT_OPTIONS = (
    ("issued_desc", "Ngày xuất mới nhất"),
    ("issued_asc", "Ngày xuất cũ nhất"),
    ("total_asc", "Tổng tiền tăng dần"),
    ("total_desc", "Tổng tiền giảm dần"),
)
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


def _vnd(amount) -> str:
    return f"{int(amount):,}".replace(",", ".") + " đ"


def _staff_now() -> datetime:
    return datetime.now(_HCM)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=_HCM)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def _staff_time_bounds(preset: str, date_from: date | None, date_to: date | None, now: datetime):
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


def _pager_pages(page: int, page_count: int) -> list[int | None]:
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


def _invoice_filter_query(filters: dict, page: int | None = None) -> str:
    items: list[tuple[str, str]] = []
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
    return urlencode(items)


def _invoice_amount_bounds(preset: str, amount_from: int | None, amount_to: int | None):
    if preset == "all" or not preset:
        return None, None, False
    if preset == "under_500k":
        return None, 500_000, True
    if preset == "from_500k":
        return 500_000, 1_000_000, True
    if preset == "from_1m":
        return 1_000_000, 2_000_000, True
    if preset == "from_2m":
        return 2_000_000, 5_000_000, True
    if preset == "from_5m":
        return 5_000_000, None, False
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
        groups = item.get("unit_price_groups") or []
        sale_price = int(discounted) if discounted is not None else unit_price
        line_discount = item.get("discount_amount")
        if line_discount is None:
            line_discount = (unit_price - sale_price) * quantity
        else:
            line_discount = int(line_discount)
        subtotal += unit_price * quantity
        product_discount += line_discount
        image_url = item.get("image_url") or item.get("gallery_url") or ""
        line_total = item.get("line_total")
        items.append({
            "product_name": item.get("product_name") or "Sản phẩm",
            "variant_id": item.get("variant_id") or "",
            "size": item.get("size") or "",
            "color": item.get("color") or "",
            "image_url": str(image_url).strip() if image_url else "",
            "quantity": quantity,
            "unit_price": unit_price,
            "discounted_unit_price": sale_price if discounted is not None or not groups else None,
            "unit_price_groups": groups,
            "discount_amount": line_discount,
            "line_total": int(line_total) if line_total is not None else sale_price * quantity,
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


# UC-23 Xác nhận đơn hàng — Danh sách/lọc đơn main–sub: AC-6, AC-9–AC-24 (specs/use-cases/ordering/UC-23-confirm-order.md)
async def list_staff_orders(
    session_factory,
    *,
    status: str | None = None,
    preset: str = "all",
    date_from: date | None = None,
    date_to: date | None = None,
    q: str = "",
    page: int | None = None,
    amount_preset: str = "all",
    amount_from: int | None = None,
    amount_to: int | None = None,
    payment_method: str | None = None,
    payment_status: str | None = None,
    selected: str | None = None,
):
    """`page` bỏ trống + có `selected` thì mở đúng trang chứa đơn đó trong danh sách đã lọc."""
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
    selected_code = (selected or "").strip().lstrip("#").upper() or None
    async with session_factory() as db, transaction(db):
        if selected_code and page is None:
            position = await repository.locate_staff_order(
                db, selected_code, status=status, created_from=created_from, created_to=created_to,
                q=keyword, amount_min=amount_min, amount_max=amount_max,
                amount_max_exclusive=amount_max_exclusive, payment_method=method,
            )
            if position:
                page_no = (position - 1) // STAFF_PAGE_SIZE + 1
        total = await repository.count_staff_orders(
            db, status=status, created_from=created_from, created_to=created_to, q=keyword,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
            payment_method=method, payment_status=pay_status,
        )
        page_count = max(1, (total + STAFF_PAGE_SIZE - 1) // STAFF_PAGE_SIZE) if total else 1
        page_no = min(page_no, page_count)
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
    if selected_code is None and orders:
        selected_code = orders[0]["order_code"]
    return {
        "selected": selected_code or "",
        "base_query": _filter_query(filters),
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


def empty_staff_orders_page(filters: dict[str, str]) -> dict:
    """Trang danh sách rỗng khi tham số lọc sai; không truy vấn DB."""
    return {
        "selected": "",
        "base_query": "",
        "orders": [],
        "total": 0,
        "page": 1,
        "page_size": STAFF_PAGE_SIZE,
        "page_count": 1,
        "range_from": 0,
        "range_to": 0,
        "pager_items": [],
        "filters": filters,
        "statuses": tuple(STAFF_ORDER_STATUS_LABELS.items()),
        "presets": STAFF_TIME_PRESETS,
        "amount_presets": STAFF_INVOICE_AMOUNT_PRESETS,
        "payment_combos": STAFF_PAYMENT_COMBOS,
        "today_hcm": _staff_now().date().isoformat(),
        "prev_query": None,
        "next_query": None,
    }


def empty_staff_invoices_page(filters: dict[str, str]) -> dict:
    """Trang hóa đơn rỗng khi tham số lọc sai; không truy vấn DB."""
    return {
        "invoices": [],
        "total": 0,
        "page": 1,
        "page_size": STAFF_INVOICE_PAGE_SIZE,
        "page_count": 1,
        "filters": filters,
        "presets": STAFF_INVOICE_TIME_PRESETS,
        "payments": STAFF_INVOICE_PAYMENT_FILTERS,
        "amount_presets": STAFF_INVOICE_AMOUNT_PRESETS,
        "sort_options": STAFF_INVOICE_SORT_OPTIONS,
        "today_hcm": _staff_now().date().isoformat(),
        "selected": "",
        "selected_invoice": None,
        "selected_missing": None,
        "filters_cleared": False,
        "pager_items": [],
        "prev_query": None,
        "next_query": None,
        "base_query": _invoice_filter_query(filters),
    }


# UC-23 Xác nhận đơn hàng — Chi tiết đơn đang chọn: AC-24 (specs/use-cases/ordering/UC-23-confirm-order.md)
async def get_staff_order(session_factory, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
        order = await repository.get_order_by_code(db, code)
        if order is None:
            return None
        details = await repository.list_order_details(db, order["order_key"])
        history_rows = await repository.list_status_history(db, order["order_key"])
        variant_keys = [row["order_detail_variant_key"] for row in details]
        variants = (
            await catalog_facade.invoice_variant_details(db, variant_keys) if variant_keys else {}
        )
        email = await identity_facade.account_email(db, order["order_account_key"])
        names = await identity_facade.account_display_names(db, [
            order["order_account_key"],
            *(row.get("order_status_history_changed_by_key") for row in history_rows),
        ])
        invoice = await repository.get_invoice_by_order_code(db, code)
    lines = []
    subtotal = 0
    for row in details:
        variant = variants.get(row["order_detail_variant_key"], {})
        amounts = ordering_service.net_line_amounts(row)
        subtotal += amounts["original_unit_price"] * amounts["quantity"]
        color = (variant.get("color_name") or "").strip()
        size = (variant.get("size_name") or "").strip()
        lines.append({
            "name": variant.get("product_name") or "Sản phẩm",
            "product_id": variant.get("product_id"),
            "sku": variant.get("variant_id") or "",
            "color": color,
            "size": size,
            "variant_label": " / ".join(part for part in (color, size) if part) or "—",
            "image_url": variant.get("image_url") or variant.get("gallery_url"),
            **amounts,
        })
    history = []
    for row in history_rows:
        changed = row["order_status_history_changed_time"].astimezone(_HCM)
        from_value = row["order_status_history_from_value"]
        to_value = row["order_status_history_to_value"]
        note = (row.get("order_status_history_note") or "").strip()
        history.append({
            "to_value": to_value,
            "from_label": STAFF_ORDER_STATUS_LABELS.get(from_value, "—") if from_value else "—",
            "to_label": STAFF_ORDER_STATUS_LABELS.get(to_value, to_value),
            "source_label": _HISTORY_SOURCE_LABELS.get(
                row["order_status_history_source"], row["order_status_history_source"],
            ),
            "actor_name": names.get(row.get("order_status_history_changed_by_key"), ""),
            "time_label": changed.strftime("%d/%m/%Y %H:%M"),
            "note": note,
        })
    history.reverse()
    status = order["order_status"]
    shipping_fee = int(order["order_shipping_fee"])
    total = int(order["order_total_price"])
    discount = max(0, subtotal - (total - shipping_fee))
    order_discount = int(order.get("order_discount_amount") or 0)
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
        "account_name": names.get(order["order_account_key"], "") or order["order_customer_name"],
        "phone": order["order_customer_phone_number"],
        "email": email,
        "address": address,
        "created_label": order["order_created_date"].astimezone(_HCM).strftime("%d/%m/%Y %H:%M"),
        "lines": lines,
        "line_count": len(lines),
        "history": history,
        "subtotal": subtotal,
        "discount_amount": discount,
        "product_discount": max(0, discount - order_discount),
        "order_discount": order_discount,
        "shipping_fee": shipping_fee,
        "total": total,
        "has_invoice": invoice is not None,
        "invoice_id": invoice["invoice_id"] if invoice else None,
        "paid_qr": order["payment_name"] == "QR" and order["order_payment_status"] == "PAID",
        **actions,
    }


# UC-23 Xác nhận đơn hàng — Kiểm tra đơn tồn tại khi mở URL selected (specs/use-cases/ordering/UC-23-confirm-order.md)
async def staff_order_exists(session_factory, order_code: str) -> bool:
    async with session_factory() as db:
        return await repository.order_status_by_code(db, order_code.strip().upper()) is not None


# UC-23 Xác nhận đơn hàng — Main Flow xác nhận: AC-1, AC-3–AC-5, AC-7–AC-8 (specs/use-cases/ordering/UC-23-confirm-order.md)
async def confirm_order(session_factory, order_code: str, employee_key):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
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


# UC-40 Bàn giao đơn cho vận chuyển — Từ chi tiết đơn UC-23 (specs/use-cases/shipping/UC-40-hand-over-to-shipping.md)
async def handoff_order(session_factory, order_code: str, employee_key) -> bool:
    """Giữ NV trên trang đơn sau bàn giao."""
    async with session_factory() as db:
        return await ordering_service.handoff_order(db, order_code, employee_key)


# UC-27 Xem hóa đơn — Danh sách/lọc hóa đơn NV: AC-3, AC-6–AC-10 (specs/use-cases/ordering/UC-27-view-invoice.md)
async def list_staff_invoices(
    session_factory,
    *,
    q: str = "",
    page: int | None = None,
    payment: str | None = None,
    preset: str = "all",
    date_from: date | None = None,
    date_to: date | None = None,
    amount_preset: str = "all",
    amount_from: int | None = None,
    amount_to: int | None = None,
    sort: str = "issued_desc",
    selected: str | None = None,
):
    """`page` bỏ trống + có `selected` thì mở đúng trang chứa hóa đơn đó."""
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
    selected_code = (selected or "").strip().upper() or None
    filters_cleared = False
    async with session_factory() as db, transaction(db):
        # Chỉ liên kết trực tiếp mới đổi trang hoặc bỏ bộ lọc để mở hóa đơn đã chọn.
        if selected_code and page is None:
            located = await repository.locate_staff_invoice(
                db, selected_code, q=keyword, payment=payment_filter,
                issued_from=issued_from, issued_to=issued_to,
                amount_min=amount_min, amount_max=amount_max,
                amount_max_exclusive=amount_max_exclusive, sort=sort_key,
            )
            if located is None:
                located = await repository.locate_staff_invoice(db, selected_code, sort=sort_key)
                if located:
                    keyword, payment_filter = "", None
                    time_preset, money_preset = "all", "all"
                    use_dates, use_amounts = (None, None), (None, None)
                    issued_from = issued_to = amount_min = amount_max = None
                    amount_max_exclusive = False
                    filters_cleared = True
            if located:
                selected_code = located["order_code"]
                page_no = (located["position"] - 1) // page_size + 1
        total = await repository.count_staff_invoices(
            db, q=keyword, payment=payment_filter,
            issued_from=issued_from, issued_to=issued_to,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
        )
        page_count = max(1, (total + page_size - 1) // page_size) if total else 1
        page_no = min(page_no, page_count)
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
    selected_row = next(
        (row for row in invoices if selected_code in (row["order_code"], row["invoice_id"])),
        None,
    )
    selected_missing = selected_code if page is None and selected_row is None else None
    if selected_row is None and invoices and selected_missing is None:
        selected_row = invoices[0]
    selected_code = selected_row["order_code"] if selected_row else None
    selected_invoice = None
    if selected_code:
        try:
            selected_invoice = await get_staff_invoice(session_factory, selected_code)
        except (LookupError, ValueError):
            selected_missing = selected_code
            selected_code = None
    pager_items = []
    for num in _pager_pages(page_no, page_count):
        if num is None:
            pager_items.append({"ellipsis": True})
        else:
            pager_items.append({
                "ellipsis": False,
                "page": num,
                "current": num == page_no,
                "query": _invoice_filter_query(filters, num),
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
        "amount_presets": STAFF_INVOICE_AMOUNT_PRESETS,
        "sort_options": STAFF_INVOICE_SORT_OPTIONS,
        "today_hcm": _staff_now().date().isoformat(),
        "selected": selected_code or "",
        "selected_invoice": selected_invoice,
        "selected_missing": selected_missing,
        "filters_cleared": filters_cleared and selected_invoice is not None,
        "pager_items": pager_items,
        "prev_query": (
            _invoice_filter_query(filters, page_no - 1) if page_no > 1 else None
        ),
        "next_query": (
            _invoice_filter_query(filters, page_no + 1)
            if page_no < page_count else None
        ),
        "base_query": _invoice_filter_query(filters),
    }


# UC-27 Xem hóa đơn — Chi tiết hóa đơn NV: AC-3–AC-5 (specs/use-cases/ordering/UC-27-view-invoice.md)
async def get_staff_invoice(session_factory, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
        invoice = await repository.get_invoice_by_order_code(db, code)
        if invoice is None:
            status = await repository.order_status_by_code(db, code)
            if status is None:
                raise LookupError("Không tìm thấy đơn hàng.")
            raise LookupError("Đơn chưa có hóa đơn")
        snapshot = _normalize_invoice_snapshot(invoice["invoice_snapshot_json"])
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
            "unit_price_groups": item["unit_price_groups"],
            "line_discount": item["discount_amount"],
            "line_total": item["line_total"],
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
        "recipient_name": customer["name"],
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