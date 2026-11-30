"""Tầng Route ordering — UI thử SSR (/dev/ordering).

Router chỉ validate input / gọi service / render Jinja. Không gọi repository.
Adapter tạm [GD]: identity demo + DbInventory/DbCatalog đến khi teammate sẵn service.
Sổ địa chỉ: gọi identity.service công khai (UC-41).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.identity import service as identity_service
from app.modules.identity.exceptions import IdentityError
from app.modules.identity.schemas import ShippingAddressCreate, ShippingAddressView
from app.modules.identity.vn_locations import VN_CITY_WARDS, list_cities
from app.modules.ordering import adapters, service
from app.modules.ordering.adapters import DEMO_CUSTOMER_EMAIL
from app.modules.ordering.exceptions import OrderingError, PriceChangedError
from app.modules.ordering.schemas import ShippingInfo
from app.modules.shopping.exceptions import ShoppingError
from app.shared.database.engine import session_factory
from app.shared.web.rendering import templates

router = APIRouter(prefix="/dev/ordering", tags=["ordering-dev"])

_ICT = timezone(timedelta(hours=7))
_VN_WEEKDAYS = (
    "Thứ Hai",
    "Thứ Ba",
    "Thứ Tư",
    "Thứ Năm",
    "Thứ Sáu",
    "Thứ Bảy",
    "Chủ Nhật",
)


def _shipping_eta_label(*, lead_min: int = 2, lead_max: int = 4) -> str:
    """Dự kiến nhận hàng theo lịch (UTC+7), giao tiêu chuẩn 2–4 ngày."""
    today = datetime.now(_ICT).date()
    start = today + timedelta(days=lead_min)
    end = today + timedelta(days=lead_max)

    def _fmt(d) -> str:
        return f"{_VN_WEEKDAYS[d.weekday()]}, {d.strftime('%d/%m')}"

    return f"Dự kiến nhận hàng: {_fmt(start)} – {_fmt(end)}"


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


def _redirect(path: str, *, ok: str | None = None, error: str | None = None, **extra: str) -> RedirectResponse:
    params: dict[str, str] = {}
    if ok:
        params["ok"] = ok
    if error:
        params["error"] = error
    params.update({k: v for k, v in extra.items() if v})
    qs = f"?{urlencode(params)}" if params else ""
    return RedirectResponse(f"{path}{qs}", status_code=303)


def _flash(request: Request) -> dict[str, str | None]:
    return {
        "flash_ok": request.query_params.get("ok"),
        "flash_error": request.query_params.get("error"),
    }


def _shipping_from_address(addr: ShippingAddressView) -> ShippingInfo:
    return ShippingInfo(
        name=addr.name,
        phone=addr.phone,
        house_number=addr.house_number,
        ward=addr.ward,
        city=addr.city,
        country=addr.country,
    )


async def _selected_shipping_address(
    db: AsyncSession,
    *,
    account_key: UUID,
    selected_raw: str | None,
) -> ShippingAddressView | None:
    addresses = await identity_service.list_shipping_addresses(db, account_key)
    if not addresses:
        return None
    if selected_raw:
        try:
            key = UUID(selected_raw)
        except ValueError:
            key = None
        if key is not None:
            for addr in addresses:
                if addr.shipping_address_key == key:
                    return addr
    for addr in addresses:
        if addr.is_default:
            return addr
    return addresses[0]


def _parse_expected_total(raw: str | None) -> Decimal | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        return Decimal(str(raw).strip())
    except InvalidOperation:
        return None


@router.get("")
async def ordering_home(request: Request, db: DbSession):
    # Ảnh hero từ seed catalog (adapter shopping tạm) — [GD]
    from app.modules.shopping import adapters as shopping_adapters

    products = await shopping_adapters.list_seed_products(db)
    hero = next((p for p in products if p.get("image_url")), products[0] if products else None)
    return templates.TemplateResponse(
        request,
        "ordering/ordering_home.html",
        {
            "title": "Thử ordering",
            "demo_customer": DEMO_CUSTOMER_EMAIL,
            "hero": hero,
            "nav_active": "home",
            **_flash(request),
        },
    )


@router.get("/checkout")
async def checkout_page(request: Request, db: DbSession):
    account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
    inv = adapters.DbInventoryGateway(db)
    pricing = adapters.DbCatalogPricing(db)
    quote = None
    quote_error = None
    labels: dict = {}
    line_display: dict = {}
    cart_empty = False
    try:
        quote = await service.build_quote(
            db, account_key=account_key, inventory=inv, pricing=pricing
        )
        labels = {
            ln.variant_key: await pricing.get_variant_label(ln.variant_key)
            for ln in quote.lines
        }
        from app.modules.shopping import adapters as shopping_adapters

        line_display = await shopping_adapters.cart_line_display(
            db, [ln.variant_key for ln in quote.lines]
        )
    except (OrderingError, ShoppingError) as exc:
        quote_error = getattr(exc, "message", str(exc))
        cart_empty = True

    addresses = await identity_service.list_shipping_addresses(db, account_key)
    selected = await _selected_shipping_address(
        db,
        account_key=account_key,
        selected_raw=request.query_params.get("selected"),
    )
    address_view = request.query_params.get("view") or ""
    if address_view not in {"", "add", "edit"}:
        address_view = ""
    if not addresses and address_view != "add":
        address_view = "add"

    editing_address: ShippingAddressView | None = None
    if address_view == "edit":
        edit_raw = request.query_params.get("edit")
        if edit_raw:
            try:
                edit_key = UUID(edit_raw)
            except ValueError:
                edit_key = None
            if edit_key is not None:
                for addr in addresses:
                    if addr.shipping_address_key == edit_key:
                        editing_address = addr
                        break
        if editing_address is None:
            address_view = ""
            return _redirect(
                "/dev/ordering/checkout",
                error="Không tìm thấy địa chỉ cần sửa",
                addr="1",
                selected=str(selected.shipping_address_key) if selected else "",
            )

    open_address_modal = request.query_params.get("addr") == "1"

    new_total = request.query_params.get("new_total")
    return templates.TemplateResponse(
        request,
        "ordering/ordering_checkout.html",
        {
            "title": "Thanh toán",
            "demo_customer": DEMO_CUSTOMER_EMAIL,
            "quote": quote,
            "labels": labels,
            "line_display": line_display,
            "quote_error": quote_error,
            "cart_empty": cart_empty,
            "new_total": new_total,
            "addresses": addresses,
            "selected_address": selected,
            "editing_address": editing_address,
            "address_view": address_view,
            "open_address_modal": open_address_modal,
            "shipping_eta": _shipping_eta_label(),
            "vn_cities": list_cities(),
            "vn_city_wards": VN_CITY_WARDS,
            "nav_active": "checkout",
            **_flash(request),
        },
    )


@router.post("/checkout/addresses")
async def checkout_add_address(
    db: DbSession,
    name: Annotated[str, Form()],
    phone: Annotated[str, Form()],
    house_number: Annotated[str, Form()],
    ward: Annotated[str, Form()],
    city: Annotated[str, Form()],
    country: Annotated[str, Form()] = "Việt Nam",
):
    """UC-41 / UC-19: thêm địa chỉ tại checkout → lưu sổ, chọn cho đơn đang đặt."""
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        created = await identity_service.add_shipping_address(
            db,
            account_key=account_key,
            data=ShippingAddressCreate(
                name=name,
                phone=phone,
                house_number=house_number,
                ward=ward,
                city=city,
                country=country or "Việt Nam",
            ),
        )
        return _redirect(
            "/dev/ordering/checkout",
            selected=str(created.shipping_address_key),
        )
    except IdentityError as exc:
        return _redirect("/dev/ordering/checkout", error=exc.message, view="add")


@router.post("/checkout/addresses/edit")
async def checkout_edit_address(
    db: DbSession,
    address_key: Annotated[str, Form()],
    name: Annotated[str, Form()],
    phone: Annotated[str, Form()],
    house_number: Annotated[str, Form()],
    ward: Annotated[str, Form()],
    city: Annotated[str, Form()],
    country: Annotated[str, Form()] = "Việt Nam",
):
    """UC-41: sửa địa chỉ tại checkout."""
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        key = UUID(address_key.strip())
        updated = await identity_service.update_shipping_address(
            db,
            account_key=account_key,
            address_key=key,
            data=ShippingAddressCreate(
                name=name,
                phone=phone,
                house_number=house_number,
                ward=ward,
                city=city,
                country=country or "Việt Nam",
            ),
        )
        return _redirect(
            "/dev/ordering/checkout",
            selected=str(updated.shipping_address_key),
        )
    except (IdentityError, ValueError) as exc:
        msg = getattr(exc, "message", "Địa chỉ không hợp lệ")
        return _redirect(
            "/dev/ordering/checkout",
            error=msg,
            view="edit",
            edit=address_key.strip() if address_key else "",
        )


@router.post("/checkout/addresses/delete")
async def checkout_delete_address(
    db: DbSession,
    address_key: Annotated[str, Form()],
    selected: Annotated[str, Form()] = "",
):
    """UC-41: xóa địa chỉ khỏi sổ tại popup checkout."""
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        key = UUID(address_key.strip())
        remaining_default = await identity_service.delete_shipping_address(
            db, account_key=account_key, address_key=key
        )
        if remaining_default is None:
            return _redirect("/dev/ordering/checkout", view="add")
        next_selected = selected.strip()
        if not next_selected or next_selected == str(key):
            next_selected = str(remaining_default.shipping_address_key)
        return _redirect(
            "/dev/ordering/checkout",
            selected=next_selected,
            addr="1",
        )
    except (IdentityError, ValueError) as exc:
        msg = getattr(exc, "message", "Địa chỉ không hợp lệ")
        return _redirect("/dev/ordering/checkout", error=msg, addr="1")


@router.post("/checkout/addresses/default")
async def checkout_set_default_address(
    db: DbSession,
    address_key: Annotated[str, Form()],
):
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        updated = await identity_service.set_default_shipping_address(
            db,
            account_key=account_key,
            address_key=UUID(address_key.strip()),
        )
        return _redirect(
            "/dev/ordering/checkout",
            selected=str(updated.shipping_address_key),
            addr="1",
        )
    except (IdentityError, ValueError) as exc:
        msg = getattr(exc, "message", "Địa chỉ không hợp lệ")
        return _redirect("/dev/ordering/checkout", error=msg, addr="1")


@router.post("/checkout/cod")
async def checkout_cod(
    db: DbSession,
    shipping_address_key: Annotated[str, Form()],
    expected_total: Annotated[str | None, Form()] = None,
):
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        addr = await identity_service.get_shipping_address(
            db,
            account_key=account_key,
            address_key=UUID(shipping_address_key.strip()),
        )
        order = await service.place_cod_order(
            db,
            account_key=account_key,
            shipping=_shipping_from_address(addr),
            inventory=adapters.DbInventoryGateway(db),
            pricing=adapters.DbCatalogPricing(db),
            expected_total=_parse_expected_total(expected_total),
        )
        return _redirect(f"/dev/ordering/orders/{order.order_code}")
    except PriceChangedError as exc:
        return _redirect(
            "/dev/ordering/checkout",
            error=exc.message,
            new_total=str(exc.new_total),
            selected=shipping_address_key.strip(),
        )
    except (OrderingError, IdentityError, ValueError) as exc:
        msg = getattr(exc, "message", "Thiếu hoặc không hợp lệ địa chỉ giao hàng")
        return _redirect(
            "/dev/ordering/checkout",
            error=msg,
            selected=shipping_address_key.strip() if shipping_address_key else "",
        )


@router.post("/checkout/qr")
async def checkout_qr(
    db: DbSession,
    shipping_address_key: Annotated[str, Form()],
    expected_total: Annotated[str | None, Form()] = None,
):
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        addr = await identity_service.get_shipping_address(
            db,
            account_key=account_key,
            address_key=UUID(shipping_address_key.strip()),
        )
        order = await service.place_qr_order(
            db,
            account_key=account_key,
            shipping=_shipping_from_address(addr),
            inventory=adapters.DbInventoryGateway(db),
            pricing=adapters.DbCatalogPricing(db),
            expected_total=_parse_expected_total(expected_total),
        )
        return _redirect(f"/dev/ordering/orders/{order.order_code}")
    except PriceChangedError as exc:
        return _redirect(
            "/dev/ordering/checkout",
            error=exc.message,
            new_total=str(exc.new_total),
            selected=shipping_address_key.strip(),
        )
    except (OrderingError, IdentityError, ValueError) as exc:
        msg = getattr(exc, "message", "Thiếu hoặc không hợp lệ địa chỉ giao hàng")
        return _redirect(
            "/dev/ordering/checkout",
            error=msg,
            selected=shipping_address_key.strip() if shipping_address_key else "",
        )


@router.get("/orders")
async def orders_list(request: Request, db: DbSession):
    account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
    status_tab = (request.query_params.get("status") or "all").strip().lower()
    q = (request.query_params.get("q") or "").strip() or None
    period = (request.query_params.get("period") or "all").strip().lower()
    try:
        page = max(1, int(request.query_params.get("page") or "1"))
    except ValueError:
        page = 1
    page_size = 10
    views, total, tab_counts = await service.list_customer_orders(
        db,
        account_key,
        page=page,
        page_size=page_size,
        status_tab=status_tab,
        q=q,
        period=period,
    )
    if status_tab not in service.STATUS_TABS:
        status_tab = "all"
    if period not in service.PERIOD_OPTIONS:
        period = "all"
    total_pages = max(1, (total + page_size - 1) // page_size) if total else 1
    if page > total_pages:
        page = total_pages
    return templates.TemplateResponse(
        request,
        "ordering/ordering_orders.html",
        {
            "title": "Đơn của tôi",
            "demo_customer": DEMO_CUSTOMER_EMAIL,
            "orders": views,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "status_tab": status_tab,
            "tab_counts": tab_counts,
            "tab_labels": service.STATUS_TAB_LABELS,
            "list_badge_label": service.list_badge_label,
            "q": q or "",
            "period": period,
            "nav_active": "orders",
            **_flash(request),
        },
    )


@router.get("/orders/{order_code}")
async def order_detail(request: Request, db: DbSession, order_code: str):
    account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
    try:
        view = await service.get_customer_order(
            db, account_key=account_key, order_code=order_code.upper()
        )
        invoice = None
        try:
            invoice = await service.get_invoice_for_customer(
                db, account_key=account_key, order_code=view.order_code
            )
        except OrderingError:
            invoice = None
    except OrderingError as exc:
        return _redirect("/dev/ordering/orders", error=exc.message)

    return templates.TemplateResponse(
        request,
        "ordering/ordering_order_detail.html",
        {
            "title": f"Đơn {view.order_code}",
            "demo_customer": DEMO_CUSTOMER_EMAIL,
            "order": view,
            "invoice": invoice,
            "nav_active": "orders",
            **_flash(request),
        },
    )


@router.post("/orders/{order_code}/cancel")
async def order_cancel_customer(db: DbSession, order_code: str):
    try:
        account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
        await service.cancel_order_by_customer(
            db,
            account_key=account_key,
            order_code=order_code.upper(),
            inventory=adapters.DbInventoryGateway(db),
        )
        return _redirect(
            f"/dev/ordering/orders/{order_code.upper()}",
            ok="Đã hủy đơn",
        )
    except OrderingError as exc:
        return _redirect(
            f"/dev/ordering/orders/{order_code.upper()}",
            error=exc.message,
        )


@router.get("/orders/{order_code}/invoice")
async def order_invoice_customer(request: Request, db: DbSession, order_code: str):
    account_key = await adapters.get_account_key_by_email(db, DEMO_CUSTOMER_EMAIL)
    try:
        invoice = await service.get_invoice_for_customer(
            db, account_key=account_key, order_code=order_code.upper()
        )
    except OrderingError as exc:
        return _redirect(
            f"/dev/ordering/orders/{order_code.upper()}",
            error=exc.message,
        )
    return templates.TemplateResponse(
        request,
        "ordering/ordering_invoice.html",
        {
            "title": f"Hóa đơn {invoice.invoice_id}",
            "demo_customer": DEMO_CUSTOMER_EMAIL,
            "invoice": invoice,
            "nav_active": "orders",
            **_flash(request),
        },
    )
