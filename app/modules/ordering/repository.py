"""Truy vấn các bảng thuộc schema ordering."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text


async def shipping_orders(db) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_code, order_status
        FROM ordering."order"
        WHERE order_status IN ('AWAITING_PICKUP', 'SHIPPING')
        ORDER BY order_created_date
    '''))
    return [dict(row) for row in result.mappings().all()]


async def shipping_order_for_update(db, order_code: str):
    result = await db.exec(text('''
        SELECT order_key, order_code, order_status, order_payment_status,
               order_shipping_fee, order_total_price, order_discount_amount,
               order_customer_name, order_customer_phone_number,
               order_customer_house_number, order_customer_ward,
               order_customer_city,
               order_account_key, order_payment_key, payment.payment_name
        FROM ordering."order" AS order_row
        JOIN ordering.payment AS payment ON payment.payment_key = order_row.order_payment_key
        WHERE order_code = :order_code FOR UPDATE OF order_row
    '''), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


async def update_shipping_status(db, order_key, old_status: str, new_status: str) -> None:
    await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = :new_status, order_updated_date = now()
        WHERE order_key = :order_key AND order_status = :old_status
    '''), params={"order_key": order_key, "old_status": old_status, "new_status": new_status})
    await db.exec(text('''
        INSERT INTO ordering.order_status_history
            (order_status_history_order_key, order_status_history_from_value,
             order_status_history_to_value, order_status_history_source)
        VALUES (:order_key, :old_status, :new_status, 'SHIPPING_SIMULATOR')
    '''), params={"order_key": order_key, "old_status": old_status, "new_status": new_status})


async def order_lines_for_delivery(db, order_key) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_product_promotion_key
        FROM ordering.order_detail WHERE order_detail_order_key = :order_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def create_delivery_invoice(db, order: dict[str, Any], snapshot: dict[str, Any]) -> None:
    await db.exec(text('''
        UPDATE ordering."order" AS order_row SET order_payment_status = 'PAID'
        WHERE order_key = :order_key AND :payment_name = 'COD' AND EXISTS (
            SELECT 1 FROM ordering.payment
            WHERE payment_key = order_row.order_payment_key AND payment_name = :payment_name
        )
    '''), params={"order_key": order["order_key"], "payment_name": order["payment_name"]})
    await db.exec(text('''
        INSERT INTO ordering.invoice (invoice_id, invoice_order_key, invoice_snapshot_json)
        VALUES (:invoice_id, :order_key, CAST(:snapshot AS jsonb))
        ON CONFLICT (invoice_order_key) DO NOTHING
    '''), params={"invoice_id": f"HD-{order['order_code']}", "order_key": order["order_key"], "snapshot": json.dumps(snapshot, ensure_ascii=False, default=str)})


async def handoff_order(db, order_code: str, employee_key) -> str | None:
    result = await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = 'AWAITING_PICKUP', order_updated_date = now()
        WHERE order_code = :order_code AND order_status = 'CONFIRMED'
        RETURNING order_key
    '''), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    if row is None:
        return None
    await db.exec(text('''
        INSERT INTO ordering.order_status_history
            (order_status_history_order_key, order_status_history_from_value,
             order_status_history_to_value, order_status_history_source,
             order_status_history_changed_by_key)
        VALUES (:order_key, 'CONFIRMED', 'AWAITING_PICKUP', 'EMPLOYEE', :employee_key)
    '''), params={"order_key": row["order_key"], "employee_key": employee_key})
    return str(row["order_key"])


async def order_status_by_code(db, order_code: str) -> str | None:
    result = await db.exec(text('''
        SELECT order_status FROM ordering."order" WHERE order_code = :order_code
    '''), params={"order_code": order_code})
    row = result.first()
    return row[0] if row else None


async def confirmed_orders(db) -> list[dict[str, Any]]:
    result = await db.exec(text('''
        SELECT order_code, order_created_date FROM ordering."order"
        WHERE order_status = 'CONFIRMED' ORDER BY order_created_date
    '''))
    return [dict(row) for row in result.mappings().all()]


async def payment_key_by_name(db, payment_name: str):
    result = await db.exec(text('''
        SELECT payment_key FROM ordering.payment WHERE payment_name = :name
    '''), params={"name": payment_name})
    row = result.first()
    if row is None:
        raise LookupError(f"Không tìm thấy phương thức thanh toán {payment_name}")
    return row[0]


async def order_code_exists(db, order_code: str) -> bool:
    result = await db.exec(text('''
        SELECT 1 FROM ordering."order" WHERE order_code = :code
    '''), params={"code": order_code})
    return result.first() is not None


async def create_customer_order(
    db,
    *,
    order_code,
    account_key,
    payment_key,
    shipping,
    shipping_fee,
    total_price,
    discount_amount=0,
    order_promotion_key=None,
    code_promotion_key=None,
):
    result = await db.exec(text('''
        INSERT INTO ordering."order" (
            order_code, order_account_key, order_payment_key,
            order_order_promotion_key, order_code_promotion_key,
            order_customer_name, order_customer_phone_number,
            order_customer_house_number, order_customer_ward, order_customer_city,
            order_discount_amount, order_shipping_fee, order_total_price,
            order_payment_status, order_status
        ) VALUES (
            :order_code, :account_key, :payment_key,
            :order_promotion_key, :code_promotion_key,
            :name, :phone, :house_number, :ward, :city,
            :discount_amount, :shipping_fee, :total_price,
            'UNPAID', 'PENDING'
        )
        RETURNING order_key, order_code, order_status, order_total_price, order_created_date
    '''), params={
        "order_code": order_code,
        "account_key": account_key,
        "payment_key": payment_key,
        "order_promotion_key": order_promotion_key,
        "code_promotion_key": code_promotion_key,
        "name": shipping["name"],
        "phone": shipping["phone"],
        "house_number": shipping["house_number"],
        "ward": shipping["ward"],
        "city": shipping["city"],
        "discount_amount": discount_amount,
        "shipping_fee": shipping_fee,
        "total_price": total_price,
    })
    return dict(result.mappings().one())


async def add_order_detail(
    db, *, order_key, variant_key, quantity, unit_price, cost_price, product_promotion_key=None,
):
    await db.exec(text('''
        INSERT INTO ordering.order_detail (
            order_detail_order_key, order_detail_variant_key, order_detail_quantity,
            order_detail_unit_price, order_detail_cost_price, order_detail_product_promotion_key
        ) VALUES (
            :order_key, :variant_key, :quantity, :unit_price, :cost_price, :product_promotion_key
        )
    '''), params={
        "order_key": order_key,
        "variant_key": variant_key,
        "quantity": quantity,
        "unit_price": unit_price,
        "cost_price": cost_price,
        "product_promotion_key": product_promotion_key,
    })


async def add_status_history(
    db, *, order_key, to_value, source, changed_by, from_value=None, note=None,
):
    await db.exec(text('''
        INSERT INTO ordering.order_status_history (
            order_status_history_order_key, order_status_history_from_value,
            order_status_history_to_value, order_status_history_source,
            order_status_history_changed_by_key, order_status_history_note
        ) VALUES (:order_key, :from_value, :to_value, :source, :changed_by, :note)
    '''), params={
        "order_key": order_key,
        "from_value": from_value,
        "to_value": to_value,
        "source": source,
        "changed_by": changed_by,
        "note": note,
    })


async def list_orders_for_account(
    db, account_key, *, status: str | None = None, statuses=None, limit: int = 50, offset: int = 0
):
    params: dict[str, Any] = {"account_key": account_key, "limit": limit, "offset": offset}
    status_clause = ""
    if statuses:
        placeholders = []
        for idx, value in enumerate(statuses):
            key = f"status_{idx}"
            placeholders.append(f":{key}")
            params[key] = value
        status_clause = f"AND order_status IN ({', '.join(placeholders)})"
    elif status:
        status_clause = "AND order_status = :status"
        params["status"] = status
    result = await db.exec(text(f'''
        SELECT order_code, order_status, order_payment_status, order_total_price,
               order_created_date, order_shipping_fee, order_discount_amount
        FROM ordering."order"
        WHERE order_account_key = :account_key {status_clause}
        ORDER BY order_created_date DESC
        LIMIT :limit OFFSET :offset
    '''), params=params)
    return [dict(row) for row in result.mappings().all()]


async def order_line_summaries_for_account(db, account_key) -> dict[str, list[tuple[Any, int]]]:
    """Map order_code -> [(variant_key, quantity), ...] for list UI."""
    result = await db.exec(text('''
        SELECT o.order_code, d.order_detail_variant_key, d.order_detail_quantity
        FROM ordering."order" o
        JOIN ordering.order_detail d ON d.order_detail_order_key = o.order_key
        WHERE o.order_account_key = :account_key
        ORDER BY o.order_created_date DESC, d.order_detail_key
    '''), params={"account_key": account_key})
    grouped: dict[str, list[tuple[Any, int]]] = {}
    for row in result.mappings().all():
        grouped.setdefault(row["order_code"], []).append(
            (row["order_detail_variant_key"], int(row["order_detail_quantity"]))
        )
    return grouped


async def count_orders_for_account(db, account_key) -> dict[str, int]:
    result = await db.exec(text('''
        SELECT order_status, COUNT(*) AS cnt
        FROM ordering."order"
        WHERE order_account_key = :account_key
        GROUP BY order_status
    '''), params={"account_key": account_key})
    return {row.order_status: int(row.cnt) for row in result}


async def get_order_for_account(db, account_key, order_code: str):
    result = await db.exec(text('''
        SELECT o.order_key, o.order_code, o.order_status, o.order_payment_status,
               o.order_total_price, o.order_shipping_fee, o.order_discount_amount,
               o.order_created_date, o.order_customer_name, o.order_customer_phone_number,
               o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
               p.payment_name
        FROM ordering."order" o
        JOIN ordering.payment p ON p.payment_key = o.order_payment_key
        WHERE o.order_account_key = :account_key AND o.order_code = :order_code
    '''), params={"account_key": account_key, "order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


async def list_order_details(db, order_key):
    result = await db.exec(text('''
        SELECT order_detail_variant_key, order_detail_quantity, order_detail_unit_price,
               order_detail_product_promotion_key
        FROM ordering.order_detail
        WHERE order_detail_order_key = :order_key
        ORDER BY order_detail_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


async def list_status_history(db, order_key):
    result = await db.exec(text('''
        SELECT order_status_history_from_value, order_status_history_to_value,
               order_status_history_source, order_status_history_note,
               order_status_history_changed_by_key, order_status_history_changed_time
        FROM ordering.order_status_history
        WHERE order_status_history_order_key = :order_key
        ORDER BY order_status_history_changed_time, order_status_history_key
    '''), params={"order_key": order_key})
    return [dict(row) for row in result.mappings().all()]


# Bỏ dấu tiếng Việt (UC-23 AC-16); không dùng extension unaccent để chạy được trên volume cũ.
_VI_ACCENTS = "áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ"
_VI_PLAIN = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
_SQL_FOLD = (
    "translate(lower({col}), "
    f"'{_VI_ACCENTS}', '{_VI_PLAIN}')"
)


def _fold_vi(value: str) -> str:
    """Chuẩn hóa tìm kiếm: lower + bỏ dấu (Thùy và Thuỳ cùng thành thuy)."""
    return value.casefold().translate(str.maketrans(_VI_ACCENTS, _VI_PLAIN))


def _ilike_pattern(raw: str | None) -> str | None:
    """Trim, bỏ # ở đầu, bỏ dấu tiếng Việt, partial match. Giới hạn 100 ký tự [GD]."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    keyword = keyword[:100]
    if not keyword:
        return None
    folded = _fold_vi(keyword)
    escaped = folded.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _phone_digits_pattern(raw: str | None) -> str | None:
    """Khi từ khóa chủ yếu là số điện thoại: bỏ khoảng trắng/gạch để khớp SĐT lưu dạng liền."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    digits = "".join(ch for ch in keyword if ch.isdigit())
    if len(digits) < 3:
        return None
    non_digit = "".join(ch for ch in keyword if not ch.isdigit() and not ch.isspace() and ch not in "-.()/+")
    if non_digit:
        return None
    digits = digits[:100]
    escaped = digits.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _staff_where(
    *, status: str | None, created_from, created_to, q: str | None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if status:
        clauses.append("o.order_status = :status")
        params["status"] = status
    if payment_method:
        clauses.append("payment.payment_name = :payment_method")
        params["payment_method"] = payment_method
    if payment_status:
        clauses.append("o.order_payment_status = :payment_status")
        params["payment_status"] = payment_status
    if created_from is not None:
        clauses.append("o.order_created_date >= :created_from")
        params["created_from"] = created_from
    if created_to is not None:
        clauses.append("o.order_created_date < :created_to")
        params["created_to"] = created_to
    if amount_min is not None:
        clauses.append("o.order_total_price >= :amount_min")
        params["amount_min"] = amount_min
    if amount_max is not None:
        op = "<" if amount_max_exclusive else "<="
        clauses.append(f"o.order_total_price {op} :amount_max")
        params["amount_max"] = amount_max
    pattern = _ilike_pattern(q)
    phone_pattern = _phone_digits_pattern(q)
    if pattern:
        code = _SQL_FOLD.format(col="o.order_code")
        name = _SQL_FOLD.format(col="o.order_customer_name")
        phone = _SQL_FOLD.format(col="o.order_customer_phone_number")
        phone_digits = "regexp_replace(o.order_customer_phone_number, '[^0-9]', '', 'g')"
        search_parts = [
            f"{code} ILIKE :q ESCAPE '\\'",
            f"{name} ILIKE :q ESCAPE '\\'",
            f"{phone} ILIKE :q ESCAPE '\\'",
        ]
        params["q"] = pattern
        if phone_pattern:
            search_parts.append(f"{phone_digits} ILIKE :q_phone ESCAPE '\\'")
            params["q_phone"] = phone_pattern
        clauses.append("(" + " OR ".join(search_parts) + ")")
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    return where, params


async def count_staff_orders(
    db, *, status: str | None = None, created_from=None, created_to=None, q: str | None = None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
) -> int:
    where, params = _staff_where(
        status=status, created_from=created_from, created_to=created_to, q=q,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
        payment_method=payment_method, payment_status=payment_status,
    )
    result = await db.exec(text(f'''
        SELECT COUNT(*) AS cnt
        FROM ordering."order" AS o
        JOIN ordering.payment AS payment ON payment.payment_key = o.order_payment_key
        {where}
    '''), params=params)
    row = result.first()
    return int(row[0]) if row else 0


async def list_staff_orders(
    db, *, status: str | None = None, created_from=None, created_to=None, q: str | None = None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    payment_method: str | None = None, payment_status: str | None = None,
    limit: int = 20, offset: int = 0,
):
    where, params = _staff_where(
        status=status, created_from=created_from, created_to=created_to, q=q,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
        payment_method=payment_method, payment_status=payment_status,
    )
    params["limit"] = limit
    params["offset"] = offset
    result = await db.exec(text(f'''
        SELECT o.order_code, o.order_status, o.order_payment_status, o.order_total_price,
               o.order_created_date, o.order_customer_name, o.order_customer_phone_number,
               payment.payment_name
        FROM ordering."order" AS o
        JOIN ordering.payment AS payment ON payment.payment_key = o.order_payment_key
        {where}
        ORDER BY o.order_created_date DESC, o.order_code DESC
        LIMIT :limit OFFSET :offset
    '''), params=params)
    return [dict(row) for row in result.mappings().all()]


_ORDER_BY_CODE_SQL = '''
    SELECT o.order_key, o.order_code, o.order_status, o.order_payment_status,
           o.order_shipping_fee, o.order_total_price, o.order_discount_amount,
           o.order_customer_name, o.order_customer_phone_number,
           o.order_customer_house_number, o.order_customer_ward, o.order_customer_city,
           o.order_account_key, o.order_order_promotion_key, o.order_code_promotion_key,
           o.order_created_date, payment.payment_name
    FROM ordering."order" AS o
    JOIN ordering.payment AS payment ON payment.payment_key = o.order_payment_key
    WHERE o.order_code = :order_code
'''


async def get_order_by_code(db, order_code: str, *, for_update: bool = False):
    sql = _ORDER_BY_CODE_SQL + (" FOR UPDATE OF o" if for_update else "")
    result = await db.exec(text(sql), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


async def confirm_order(db, order_key) -> int:
    result = await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = 'CONFIRMED', order_updated_date = now()
        WHERE order_key = :order_key AND order_status = 'PENDING'
    '''), params={"order_key": order_key})
    return int(result.rowcount or 0)


async def cancel_order(db, order_key, from_status: str) -> int:
    result = await db.exec(text('''
        UPDATE ordering."order"
        SET order_status = 'CANCELLED', order_updated_date = now()
        WHERE order_key = :order_key AND order_status = :from_status
    '''), params={"order_key": order_key, "from_status": from_status})
    return int(result.rowcount or 0)


async def get_invoice_by_order_code(db, order_code: str):
    result = await db.exec(text('''
        SELECT invoice.invoice_id, invoice.invoice_created_date, invoice.invoice_snapshot_json,
               o.order_code
        FROM ordering.invoice AS invoice
        JOIN ordering."order" AS o ON o.order_key = invoice.invoice_order_key
        WHERE o.order_code = :order_code
    '''), params={"order_code": order_code})
    row = result.mappings().one_or_none()
    return dict(row) if row else None


# UC-27 1a: tổng thanh toán đã lưu trong snapshot (total_payment; seed cũ total_price).
_INVOICE_TOTAL_SQL = """
COALESCE(
    NULLIF(invoice.invoice_snapshot_json->>'total_payment', '')::numeric,
    NULLIF(invoice.invoice_snapshot_json->>'total_price', '')::numeric,
    0
)
"""


def _staff_invoice_where(
    *,
    q: str | None = None,
    payment: str | None = None,
    issued_from=None,
    issued_to=None,
    amount_min: int | None = None,
    amount_max: int | None = None,
    amount_max_exclusive: bool = False,
):
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if payment:
        clauses.append("payment.payment_name = :payment")
        params["payment"] = payment
    if issued_from is not None:
        clauses.append("invoice.invoice_created_date >= :issued_from")
        params["issued_from"] = issued_from
    if issued_to is not None:
        clauses.append("invoice.invoice_created_date < :issued_to")
        params["issued_to"] = issued_to
    if amount_min is not None:
        clauses.append(f"({_INVOICE_TOTAL_SQL}) >= :amount_min")
        params["amount_min"] = amount_min
    if amount_max is not None:
        op = "<" if amount_max_exclusive else "<="
        clauses.append(f"({_INVOICE_TOTAL_SQL}) {op} :amount_max")
        params["amount_max"] = amount_max
    pattern = _ilike_pattern(q)
    if pattern:
        invoice_id = _SQL_FOLD.format(col="invoice.invoice_id")
        code = _SQL_FOLD.format(col="o.order_code")
        name = _SQL_FOLD.format(col="o.order_customer_name")
        phone = _SQL_FOLD.format(col="o.order_customer_phone_number")
        clauses.append(
            f"({invoice_id} ILIKE :q ESCAPE '\\'"
            f" OR {code} ILIKE :q ESCAPE '\\'"
            f" OR {name} ILIKE :q ESCAPE '\\'"
            f" OR {phone} ILIKE :q ESCAPE '\\')"
        )
        params["q"] = pattern
    where = "WHERE " + " AND ".join(clauses) if clauses else ""
    return where, params


_INVOICE_FROM = '''
        FROM ordering.invoice AS invoice
        JOIN ordering."order" AS o ON o.order_key = invoice.invoice_order_key
        JOIN ordering.payment AS payment ON payment.payment_key = o.order_payment_key
'''


async def count_staff_invoices(
    db, *, q: str | None = None, payment: str | None = None,
    issued_from=None, issued_to=None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
) -> int:
    where, params = _staff_invoice_where(
        q=q, payment=payment, issued_from=issued_from, issued_to=issued_to,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
    )
    result = await db.exec(text(f'''
        SELECT count(*)
        {_INVOICE_FROM}
        {where}
    '''), params=params)
    row = result.first()
    return int(row[0]) if row else 0


_INVOICE_SORT_SQL = {
    "issued_desc": "invoice.invoice_created_date DESC, invoice.invoice_id DESC",
    "issued_asc": "invoice.invoice_created_date ASC, invoice.invoice_id ASC",
    "total_asc": f"({_INVOICE_TOTAL_SQL}) ASC NULLS LAST, invoice.invoice_created_date DESC",
    "total_desc": f"({_INVOICE_TOTAL_SQL}) DESC NULLS LAST, invoice.invoice_created_date DESC",
}


async def list_staff_invoices(
    db, *, q: str | None = None, payment: str | None = None,
    issued_from=None, issued_to=None,
    amount_min: int | None = None, amount_max: int | None = None,
    amount_max_exclusive: bool = False,
    sort: str = "issued_desc",
    limit: int = 20, offset: int = 0,
):
    where, params = _staff_invoice_where(
        q=q, payment=payment, issued_from=issued_from, issued_to=issued_to,
        amount_min=amount_min, amount_max=amount_max,
        amount_max_exclusive=amount_max_exclusive,
    )
    params["limit"] = limit
    params["offset"] = offset
    order_by = _INVOICE_SORT_SQL.get(sort) or _INVOICE_SORT_SQL["issued_desc"]
    result = await db.exec(text(f'''
        SELECT invoice.invoice_id, invoice.invoice_created_date,
               o.order_code, o.order_customer_name, o.order_customer_phone_number,
               ({_INVOICE_TOTAL_SQL}) AS invoice_total,
               payment.payment_name
        {_INVOICE_FROM}
        {where}
        ORDER BY {order_by}
        LIMIT :limit OFFSET :offset
    '''), params=params)
    return [dict(row) for row in result.mappings().all()]
