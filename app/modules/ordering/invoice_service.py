"""Đọc hóa đơn đã phát hành cho storefront và khu vực nhân viên."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import UUID

from app.modules.ordering import invoice_repository, models

_PAGE_SIZE = 20
_PAYMENT_LABELS = {"COD": "Thanh toán khi nhận hàng (COD)", "QR": "Chuyển khoản QR"}


class InvoiceUnavailableError(LookupError):
    """Đơn của khách chưa có hóa đơn được phép hiển thị."""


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
        items.append({
            "name": line.get("product_name") or line.get("label") or line.get("variant_id"),
            "variant_id": line.get("variant_id"),
            "size": line.get("size"),
            "quantity": line.get("quantity"),
            "unit_price": unit_price,
            "discounted_unit_price": (
                _vnd_amount(line["discounted_unit_price"]) if "discounted_unit_price" in line else unit_price
            ),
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
        "payment_method": _PAYMENT_LABELS.get(payment_method, payment_method),
        "subtotal": _vnd_amount(snapshot.get("subtotal")),
        "product_discount": _vnd_amount(snapshot.get("product_discount")),
        "order_discount": _vnd_amount(snapshot.get("order_discount", snapshot.get("discount_amount"))),
        "shipping_fee": _vnd_amount(snapshot.get("shipping_fee")),
        "total_payment": _vnd_amount(snapshot.get("total_payment", snapshot.get("total_price"))),
    }


async def customer_invoice_id_for_order(session_factory, account_key: UUID, order_code: str) -> str | None:
    async with session_factory() as db:
        return await invoice_repository.customer_invoice_id(db, account_key, order_code.upper())


async def staff_invoice_id_for_order(session_factory, order_code: str) -> str | None:
    async with session_factory() as db:
        return await invoice_repository.staff_invoice_id(db, order_code.upper())


async def get_customer_invoice(session_factory, account_key: UUID, order_code: str) -> dict | None:
    order_code = order_code.upper()
    async with session_factory() as db:
        row = await invoice_repository.customer_invoice_for_order(db, account_key, order_code)
        if row is None:
            return None
        status, invoice = row
        if status != "DELIVERED" or invoice is None:
            raise InvoiceUnavailableError
        return _invoice_view(invoice, order_code)


async def get_staff_invoice(session_factory, invoice_id: str) -> dict | None:
    async with session_factory() as db:
        row = await invoice_repository.staff_invoice_by_id(db, invoice_id.upper())
        if row is None:
            return None
        invoice, order_code = row
        return _invoice_view(invoice, order_code)


async def list_staff_invoices(session_factory, *, q: str, page: int) -> dict:
    async with session_factory() as db:
        entries, page, last_page = await invoice_repository.list_staff_invoices(
            db, search=q.strip().upper(), page=page, page_size=_PAGE_SIZE,
        )
        return {"invoices": entries, "page": page, "last_page": last_page, "q": q.strip()}
