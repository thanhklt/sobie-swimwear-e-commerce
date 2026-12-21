"""UC-19 đặt hàng COD, UC-20 đặt hàng QR, UC-31 xem trước ưu đãi trên giỏ và checkout.

Trừ tồn, áp khuyến mãi / tăng lượt và tạo đơn trong cùng một transaction.
"""

from __future__ import annotations

import hmac
import json
import secrets
from decimal import Decimal
from uuid import UUID

from pydantic import ValidationError

from app.config.settings import Config
from app.config.store import STORE_SHIPPING_FEE
from app.database.transaction import transaction
from app.modules.catalog import facade as catalog_facade
from app.modules.catalog.facade import get_cart_variants
from app.modules.identity import facade as identity_service
from app.modules.ordering import errors
from app.modules.ordering.repository import orders as order_repository
from app.modules.ordering.schemas import OrderLine, ShippingInfo
from app.modules.promotion import facade as promotion_facade
from app.modules.shopping import facade as shopping_facade
from app.shared.money import discounted_price


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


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
        quote_product_lines = [
            (
                int(line["original_unit_price"]),
                int(line["quantity"]),
                Decimal(str(line["discount_percentage"])),
                line["product_campaign_key"],
            )
            if line.get("product_campaign_key")
            else (
                int(line["original_unit_price"]),
                int(line["quantity"]),
                Decimal(str(line["discount_percentage"])),
            )
            for line in lines
            if line.get("sellable")
            and line.get("in_stock")
            and line.get("product_promotion_key")
            and line.get("discount_percentage") is not None
        ]
        if cart["cart_count"]:
            quote_kwargs = {"voucher_code": code}
            if quote_product_lines:
                quote_kwargs["product_lines"] = quote_product_lines
            discount = await promotion_facade.quote_order_discount(db, subtotal, **quote_kwargs)
        else:
            discount = {
                "selected_discount": 0,
                "selected_source": "NONE",
                "selected_promotion_label": "Không có ưu đãi đơn hàng",
                "notice": None,
            }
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
            raise errors.MissingShippingInfoError(f"Vui lòng nhập {', '.join(missing)}.") from exc
        raise errors.MissingShippingInfoError("Vui lòng nhập thông tin nhận hàng đầy đủ và hợp lệ.") from exc
    code = (voucher_code or "").strip() or None

    async with session_factory() as db, transaction(db):
        quantities = await shopping_facade.list_cart_variant_quantities(db, account_key, for_update=True)
        if not quantities:
            raise errors.EmptyCartError("Giỏ hàng trống.")

        stock = await catalog_facade.lock_stock(db, quantities, mode="update")
        variants = await get_cart_variants(db, quantities)
        product_promotions = await promotion_facade.product_promotions_for_products(
            db, {variant.variant_product_key for variant in variants.values() if variant.sellable},
        )
        product_promotions = promotion_facade.filter_affordable_product_promotions(
            product_promotions,
            [
                (variant.variant_product_key, int(variant.variant_sell_price or 0), qty)
                for vk, qty in quantities.items()
                if (variant := variants.get(vk)) is not None
                and variant.sellable
                and (stock.get(vk) or {}).get("quantity", 0) >= qty
            ],
        )
        lines: list[OrderLine] = []
        product_lines = []
        campaign_spends: dict[object, int] = {}
        subtotal = 0
        for variant_key, quantity in quantities.items():
            variant = variants.get(variant_key)
            if variant is None:
                raise errors.InsufficientStockError("Có sản phẩm không còn bán.")
            locked = stock.get(variant_key)
            available = locked["quantity"] if locked is not None else 0
            if not variant.sellable or quantity > available:
                label = f"{variant.product_name} (size {variant.size_name})"
                if not variant.sellable:
                    raise errors.InsufficientStockError(f"{label} không còn được bán.")
                raise errors.InsufficientStockError(f"Không đủ tồn cho {label}.")
            unit_price = int(variant.variant_sell_price or 0)
            cost_price = int(await catalog_facade.get_cost_price(db, variant_key) or 0)
            product_promotion = product_promotions.get(variant.variant_product_key)
            product_promotion_key = None
            sale_price = unit_price
            if product_promotion is not None:
                product_promotion_key = product_promotion["promotion_key"]
                percentage = product_promotion["discount_percentage"]
                sale_price = discounted_price(unit_price, percentage)
                campaign_key = product_promotion.get("campaign_key")
                if campaign_key is not None:
                    product_lines.append((unit_price, quantity, percentage, campaign_key))
                    line_disc = (unit_price - sale_price) * quantity
                    if line_disc > 0:
                        campaign_spends[campaign_key] = campaign_spends.get(campaign_key, 0) + line_disc
                else:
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
            raise errors.DiscountChangedError(discount["notice"])
        if (
            not valid_previous_quote
            or previous_quote["subtotal"] != subtotal
            or discount.get("requires_reconfirm")
        ):
            raise errors.DiscountChangedError(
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
                raise errors.DiscountChangedError("Vui lòng xác nhận lại tổng thanh toán trước khi đặt hàng.")
        discount_amount = int(discount.get("selected_discount") or 0)
        net_amounts = _allocate_net_amounts(lines, subtotal, discount_amount)
        total_price = subtotal - discount_amount + shipping_fee
        payment_key = await order_repository.read_a_payment_key_by_name(db, payment_name)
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
            if not await order_repository.read_a_order_code_exists(db, order_code):
                break
        else:
            raise RuntimeError("Không tạo được mã đơn.")

        selected_promotion_key = discount.get("selected_promotion_key")
        selected_campaign_key = discount.get("selected_campaign_key")
        if selected_promotion_key and selected_campaign_key is not None and discount_amount > 0:
            campaign_spends[selected_campaign_key] = campaign_spends.get(selected_campaign_key, 0) + discount_amount

        voucher_exhausted = False
        campaign_exhausted = False
        # Khóa chiến dịch trước khuyến mãi con như khi ngừng chiến dịch.
        if campaign_spends:
            budget_consumed = await promotion_facade.consume_campaign_budgets(db, campaign_spends)
            if not budget_consumed:
                raise errors.DiscountChangedError(
                    "Hạn mức chiến dịch khuyến mãi vừa thay đổi hoặc đã hết. Vui lòng xác nhận lại tổng thanh toán."
                )
            campaign_exhausted = budget_consumed == "EXHAUSTED"

        if selected_promotion_key:
            consumed = await promotion_facade.consume_promotion(db, selected_promotion_key)
            if not consumed:
                raise errors.DiscountChangedError(
                    "Khuyến mãi vừa hết lượt hoặc không còn hiệu lực. Vui lòng xác nhận lại tổng thanh toán."
                )
            voucher_exhausted = code_promo_key is not None and consumed == "EXHAUSTED"

        stock_exhausted = False
        for line in lines:
            try:
                await catalog_facade.deduct_stock(db, line.variant_key, line.quantity)
            except ValueError as exc:
                raise errors.InsufficientStockError(str(exc)) from exc
            if stock[line.variant_key]["quantity"] == line.quantity > 0:
                stock_exhausted = True

        order = await order_repository.create_a_order(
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
            await order_repository.create_a_order_detail(
                db,
                order_key=order["order_key"],
                variant_key=line.variant_key,
                quantity=line.quantity,
                unit_price=line.unit_price,
                cost_price=line.cost_price,
                net_amount=net_amounts[line.variant_key],
                product_promotion_key=line.product_promotion_key,
            )
        await order_repository.create_a_order_status_history(
            db,
            order_key=order["order_key"],
            to_value="PENDING",
            source="CUSTOMER",
            changed_by=account_key,
        )
        await shopping_facade.remove_ordered_variants(
            db, account_key, [line.variant_key for line in lines]
        )
    if stock_exhausted or campaign_exhausted:
        await catalog_facade.invalidate_product_list()
    if voucher_exhausted or campaign_exhausted:
        await catalog_facade.invalidate_home_vouchers()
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
