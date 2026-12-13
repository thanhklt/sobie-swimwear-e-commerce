"""UC-27 xem hóa đơn (chỉ đọc): trang hóa đơn của khách, danh sách và khung chi tiết của Nhân viên."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import urlencode
from uuid import UUID

from app.database.transaction import transaction
from app.modules.ordering import errors, models
from app.modules.ordering.repository import invoices as invoice_repository
from app.modules.ordering.repository import orders as order_repository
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

STAFF_INVOICE_PAGE_SIZE = 20
STAFF_INVOICE_TIME_PRESETS = STAFF_TIME_PRESETS[:-1] + (("custom", "Thời gian tùy chỉnh"),)
STAFF_INVOICE_PAYMENT_FILTERS = (
    ("", "Tất cả phương thức"),
    ("COD", "COD"),
    ("QR", "Chuyển khoản QR"),
)
STAFF_INVOICE_SORT_OPTIONS = (
    ("issued_desc", "Ngày xuất mới nhất"),
    ("issued_asc", "Ngày xuất cũ nhất"),
    ("total_asc", "Tổng tiền tăng dần"),
    ("total_desc", "Tổng tiền giảm dần"),
)
_CUSTOMER_PAYMENT_LABELS = {"COD": "Thanh toán khi nhận hàng (COD)", "QR": "Chuyển khoản QR"}


def _vnd_amount(value: object) -> int | None:
    if value is None:
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return int(amount.to_integral_value(rounding=ROUND_HALF_UP)) if amount.is_finite() else None


def _invoice_view(invoice: models.Invoice, order_code: str) -> dict:
    snapshot = invoice.invoice_snapshot_json
    customer = snapshot.get("customer") or {}
    address = customer.get("address") or snapshot.get("address")
    if isinstance(address, dict):
        address = ", ".join(
            address[field] for field in ("house_number", "ward", "city", "country") if address.get(field)
        )

    items = []
    for line in snapshot.get("items") or snapshot.get("lines") or []:
        unit_price = _vnd_amount(line.get("unit_price"))
        discounted_price = _vnd_amount(line.get("discounted_unit_price", line.get("unit_price")))
        quantity = line.get("quantity")
        line_total = _vnd_amount(line.get("line_total"))
        if line_total is None and isinstance(quantity, int) and discounted_price is not None:
            line_total = discounted_price * quantity
        items.append({
            "name": line.get("product_name") or line.get("label") or line.get("variant_id"),
            "variant_id": line.get("variant_id"),
            "size": line.get("size"),
            "quantity": quantity,
            "unit_price": unit_price,
            "discounted_unit_price": discounted_price,
            "unit_price_groups": line.get("unit_price_groups") or [],
            "line_total": line_total,
            "discount_amount": _vnd_amount(line.get("discount_amount")),
        })
    payment_method = snapshot.get("payment_method")
    return {
        "invoice_id": invoice.invoice_id,
        "order_code": order_code,
        "created_at": invoice.invoice_created_date,
        "items": items,
        "recipient": customer.get("name") or snapshot.get("customer_name"),
        "phone": customer.get("phone") or snapshot.get("customer_phone"),
        "address": address,
        "email": customer.get("email") or snapshot.get("customer_email"),
        "payment_method": _CUSTOMER_PAYMENT_LABELS.get(payment_method, payment_method),
        "subtotal": _vnd_amount(snapshot.get("subtotal")),
        "product_discount": _vnd_amount(snapshot.get("product_discount")),
        "order_discount": _vnd_amount(snapshot.get("order_discount", snapshot.get("discount_amount"))),
        "shipping_fee": _vnd_amount(snapshot.get("shipping_fee")),
        "total_payment": _vnd_amount(snapshot.get("total_payment", snapshot.get("total_price"))),
    }


async def customer_invoice_id_for_order(session_factory, account_key: UUID, order_code: str) -> str | None:
    async with session_factory() as db:
        return await invoice_repository.read_a_invoice_id_for_customer(db, account_key, order_code.upper())


async def get_customer_invoice(session_factory, account_key: UUID, order_code: str) -> dict | None:
    order_code = order_code.upper()
    async with session_factory() as db:
        row = await invoice_repository.read_a_invoice_for_customer(db, account_key, order_code)
        if row is None:
            return None
        status, invoice = row
        if status != "DELIVERED" or invoice is None:
            raise errors.InvoiceUnavailableError
        return _invoice_view(invoice, order_code)


async def get_staff_invoice_by_id(session_factory, invoice_id: str) -> dict | None:
    async with session_factory() as db:
        row = await invoice_repository.read_a_invoice_by_id(db, invoice_id.upper())
        if row is None:
            return None
        invoice, order_code = row
        return _invoice_view(invoice, order_code)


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
            located = await invoice_repository.read_a_staff_invoice_position(
                db, selected_code, q=keyword, payment=payment_filter,
                issued_from=issued_from, issued_to=issued_to,
                amount_min=amount_min, amount_max=amount_max,
                amount_max_exclusive=amount_max_exclusive, sort=sort_key,
            )
            if located is None:
                located = await invoice_repository.read_a_staff_invoice_position(db, selected_code, sort=sort_key)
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
        total = await invoice_repository.read_a_staff_invoice_count(
            db, q=keyword, payment=payment_filter,
            issued_from=issued_from, issued_to=issued_to,
            amount_min=amount_min, amount_max=amount_max,
            amount_max_exclusive=amount_max_exclusive,
        )
        page_count = max(1, (total + page_size - 1) // page_size) if total else 1
        page_no = min(page_no, page_count)
        rows = await invoice_repository.read_staff_invoices(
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
            selected_invoice = await get_staff_invoice_by_order(session_factory, selected_code)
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


async def get_staff_invoice_by_order(session_factory, order_code: str):
    code = order_code.strip().upper()
    async with session_factory() as db, transaction(db):
        invoice = await invoice_repository.read_a_invoice_by_order_code(db, code)
        if invoice is None:
            status = await order_repository.read_a_order_status_by_code(db, code)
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
