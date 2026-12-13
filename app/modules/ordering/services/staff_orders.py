"""UC-23 xác nhận đơn, UC-22 phần danh sách của Nhân viên, UC-40 bàn giao, UC-41 tìm đơn trên portal."""

from __future__ import annotations

from datetime import date
from urllib.parse import urlencode

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.identity import facade as identity_facade
from app.modules.ordering import errors
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.services import customer_orders
from app.modules.ordering.services._staff_listing import (
    STAFF_INVOICE_AMOUNT_PRESETS,
    STAFF_TIME_PRESETS,
    _HCM,
    _invoice_amount_bounds,
    _pager_pages,
    _payment_label,
    _payment_status_label,
    _staff_now,
    _staff_time_bounds,
    _vnd,
)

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
_HISTORY_SOURCE_LABELS = {
    "CUSTOMER": "Khách hàng",
    "EMPLOYEE": "Nhân viên",
    "SYSTEM": "Hệ thống",
    "SHIPPING_SIMULATOR": "Đơn vị vận chuyển",
}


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


def _staff_actions(status: str) -> dict[str, bool]:
    return {
        "can_confirm": status == "PENDING",
        "can_cancel": status in STAFF_CANCELLABLE,
        "can_handoff": status == "CONFIRMED",
        "can_view_invoice": status == "DELIVERED",
    }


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
            position = await order_repository.read_a_staff_order_position(
                db, selected_code, status=status, created_from=created_from, created_to=created_to,
                q=keyword, amount_min=amount_min, amount_max=amount_max,
                amount_max_exclusive=amount_max_exclusive, payment_method=method,
            )
            if position:
                page_no = (position - 1) // STAFF_PAGE_SIZE + 1
        total = await order_repository.read_a_staff_order_count(
            db, status=status, created_from=created_from, created_to=created_to, q=keyword,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
            payment_method=method, payment_status=pay_status,
        )
        page_count = max(1, (total + STAFF_PAGE_SIZE - 1) // STAFF_PAGE_SIZE) if total else 1
        page_no = min(page_no, page_count)
        rows = await order_repository.read_staff_orders(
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


async def get_staff_order(session_factory, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
        order = await order_repository.read_a_order_by_code(db, code)
        if order is None:
            return None
        details = await order_repository.read_order_details(db, order["order_key"])
        history_rows = await order_repository.read_order_status_histories(db, order["order_key"])
        variant_keys = [row["order_detail_variant_key"] for row in details]
        variants = (
            await catalog_facade.invoice_variant_details(db, variant_keys) if variant_keys else {}
        )
        email = await identity_facade.account_email(db, order["order_account_key"])
        names = await identity_facade.account_display_names(db, [
            order["order_account_key"],
            *(row.get("order_status_history_changed_by_key") for row in history_rows),
        ])
        invoice = await invoice_repository.read_a_invoice_by_order_code(db, code)
    lines = []
    subtotal = 0
    for row in details:
        variant = variants.get(row["order_detail_variant_key"], {})
        amounts = customer_orders.net_line_amounts(row)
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


async def staff_order_exists(session_factory, order_code: str) -> bool:
    async with session_factory() as db:
        return await order_repository.read_a_order_status_by_code(db, order_code.strip().upper()) is not None


async def confirm_order(session_factory, order_code: str, employee_key):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
        order = await order_repository.read_a_order_by_code(db, code, for_update=True)
        if order is None:
            raise LookupError("Không tìm thấy đơn hàng.")
        status = order["order_status"]
        if status != "PENDING":
            label = STAFF_ORDER_STATUS_LABELS.get(status, status)
            raise ValueError(f"Đơn đang ở trạng thái «{label}».")
        if order["payment_name"] == "QR" and order["order_payment_status"] != "PAID":
            raise ValueError("Đơn chưa được thanh toán")
        updated = await order_repository.update_a_order_to_confirmed(db, order["order_key"])
        if updated != 1:
            raise RuntimeError("Xác nhận không thành công.")
        await order_repository.create_a_order_status_history(
            db, order_key=order["order_key"], from_value="PENDING", to_value="CONFIRMED",
            source="EMPLOYEE", changed_by=employee_key,
        )
    return "CONFIRMED"


async def handoff_order(session_factory, order_code: str, employee_key) -> bool:
    """UC-40 bàn giao từ chi tiết đơn: E2 LookupError khi không có đơn; E1 ValueError kèm trạng thái thực tế."""
    async with session_factory() as db, transaction(db):
        normalized_code = order_code.strip().upper()
        order_key = await order_repository.update_a_order_to_awaiting_pickup(db, normalized_code, employee_key)
        if order_key is not None:
            return True
        current_status = await order_repository.read_a_order_status_by_code(db, normalized_code)
        if current_status is None:
            raise LookupError("Không tìm thấy đơn.")
        label = errors.ORDER_STATUS_LABELS.get(current_status, current_status)
        raise ValueError(
            f"Đơn đang ở trạng thái «{label}»; chỉ bàn giao được khi đơn «Đã xác nhận»."
        )


async def search_staff_orders(db, q: str, limit: int) -> tuple[list[dict], int]:
    if not q.lstrip("#").strip():
        return [], 0
    rows = await order_repository.read_staff_orders(db, q=q, limit=limit)
    total = await order_repository.read_a_staff_order_count(db, q=q)
    for row in rows:
        status = row["order_status"]
        row["status_label"] = STAFF_ORDER_STATUS_LABELS.get(status, status)
    return rows, total
