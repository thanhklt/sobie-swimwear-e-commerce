"""UC-31: tính, xác nhận, trừ và hoàn lượt khuyến mãi cùng hạn mức ngân sách VND của Chiến dịch
khi đặt hoặc hủy đơn (ordering gọi qua facade); giá sau khuyến mãi theo sản phẩm (UC-28 AC-1)."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Iterable, Literal
from uuid import UUID

from app.modules.catalog import facade as catalog
from app.modules.promotion import schemas
from app.modules.promotion.repository import campaigns as campaign_repository
from app.modules.promotion.repository import promotions as promotion_repository
from app.modules.promotion.services._common import _format_vnd_plain
from app.shared.money import discounted_price, percent_of


def _format_percent_vi(value: Decimal) -> str:
    fixed = f"{Decimal(value):.2f}".rstrip("0").rstrip(".")
    return fixed.replace(".", ",") + "%"


def _build_selected_promotion_label(
    selected: dict[str, Any] | None,
    source: str,
    amount: int,
    fallback_code: str,
) -> str:
    if not selected or source == "NONE":
        return "Không có ưu đãi đơn hàng"
    pct_text = _format_percent_vi(Decimal(selected["discount_percentage"]))
    amount_text = _format_vnd_plain(amount)
    threshold = int(selected.get("threshold_price") or 0)
    threshold_clause = f" cho đơn từ {_format_vnd_plain(threshold)}" if threshold > 0 else ""
    if source == "CODE":
        code = selected.get("code") or fallback_code
        return f"Đã áp dụng mã {code}: Giảm {pct_text} (-{amount_text}){threshold_clause}"
    return f"Đang áp dụng ưu đãi đơn hàng: Giảm {pct_text} (-{amount_text}){threshold_clause}"


def affordable_sale_price(sell_price: int, promotion: dict[str, Any] | None) -> int | None:
    """Giá cho một đơn vị khi ngân sách đủ trả phần chênh lệch."""
    if not promotion or sell_price <= 0:
        return None
    sale_price = discounted_price(sell_price, Decimal(promotion["discount_percentage"]))
    remaining = promotion.get("campaign_remaining_budget")
    if remaining is not None and sell_price - sale_price > int(remaining):
        return None
    return sale_price


async def product_price(db, product_id: str, sell_price: int) -> tuple[int, str | None]:
    product_key = await catalog.active_product_key(db, product_id)
    if product_key is None:
        return sell_price, None
    promotion = await promotion_repository.read_a_promotion_for_product(db, product_key)
    sale_price = affordable_sale_price(sell_price, promotion)
    if sale_price is None:
        return sell_price, None
    return sale_price, promotion["promotion_id"]


async def product_promotions_for_products(
    db, product_keys: Iterable[UUID],
) -> dict[UUID, dict[str, Any]]:
    return await promotion_repository.read_promotions_for_products(db, product_keys)


def filter_affordable_product_promotions(
    promotions_by_product: dict[UUID, dict[str, Any]],
    product_usages: Iterable[tuple[UUID, int, int]],
) -> dict[UUID, dict[str, Any]]:
    """Loại bỏ các KM sản phẩm thuộc chiến dịch không còn đủ hạn mức VND cho tổng giảm sản phẩm trên giỏ/đơn."""
    if not promotions_by_product:
        return {}
    spend_by_campaign: dict[Any, int] = defaultdict(int)
    budget_by_campaign: dict[Any, int] = {}
    for product_key, unit_price, quantity in product_usages:
        if quantity <= 0 or unit_price <= 0:
            continue
        promo = promotions_by_product.get(product_key)
        if not promo:
            continue
        ck = promo.get("campaign_key")
        rem = promo.get("campaign_remaining_budget")
        if ck is None or rem is None:
            continue
        pct = Decimal(promo["discount_percentage"])
        line_disc = (unit_price - discounted_price(unit_price, pct)) * quantity
        spend_by_campaign[ck] += line_disc
        budget_by_campaign[ck] = int(rem)

    unaffordable = {
        ck
        for ck, spend in spend_by_campaign.items()
        if budget_by_campaign.get(ck, 0) <= 0 or spend > budget_by_campaign[ck]
    }
    if not unaffordable:
        return dict(promotions_by_product)
    return {
        pk: promo
        for pk, promo in promotions_by_product.items()
        if promo.get("campaign_key") not in unaffordable
    }


async def product_promotion_discount(db, promotion_key) -> Decimal | None:
    """Thông tin dùng để tính đơn giá sau giảm trong snapshot hóa đơn."""
    return await promotion_repository.read_a_product_promotion_discount(db, promotion_key)


def _unpack_product_lines(
    product_lines: Iterable[tuple[Any, ...]],
) -> tuple[int, dict[str, int]]:
    total_discount = 0
    by_campaign: dict[str, int] = defaultdict(int)
    for entry in product_lines:
        price, quantity, pct = int(entry[0]), int(entry[1]), Decimal(entry[2])
        ck = entry[3] if len(entry) >= 4 else None
        disc = (price - discounted_price(price, pct)) * quantity
        total_discount += disc
        if ck is not None and str(ck):
            by_campaign[str(ck)] += disc
    return total_discount, by_campaign


def _campaign_can_afford(
    row: dict[str, Any],
    order_discount: int,
    product_spend_by_campaign: dict[str, int],
) -> bool:
    rem = row.get("campaign_remaining_budget")
    if rem is None:
        return True
    ck_str = str(row.get("campaign_key") or "")
    already_used_in_order = product_spend_by_campaign.get(ck_str, 0) if ck_str else 0
    return int(rem) > 0 and (order_discount + already_used_in_order) <= int(rem)


async def quote_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    product_lines: Iterable[tuple[Any, ...]] = (), now: datetime | None = None,
) -> dict[str, Any]:
    """UC-31: subtotal đầu vào đã cộng giá sau khuyến mãi sản phẩm.

    product_lines gồm (giá gốc, số lượng, phần trăm giảm[, campaign_key]) để trả tổng tiền giảm sản phẩm
    và kiểm tra hạn mức ngân sách còn lại của chiến dịch khi cùng chiến dịch có cả KM sản phẩm và KM hóa đơn/voucher.
    """
    now = now or datetime.now(UTC)
    product_discount, product_spend_by_campaign = _unpack_product_lines(product_lines)
    # Read-only: caller may already hold a transaction (checkout); do not open a nested one.
    raw_orders = await promotion_repository.read_promotions_eligible_for_order(db, subtotal, now)
    affordable_orders = [
        r
        for r in raw_orders
        if _campaign_can_afford(
            r,
            percent_of(subtotal, Decimal(r["discount_percentage"])),
            product_spend_by_campaign,
        )
    ]
    best_order = max(
        affordable_orders,
        key=lambda r: percent_of(subtotal, Decimal(r["discount_percentage"])),
        default=None,
    )
    selected = None
    source = "NONE"
    amount = 0
    notice = None
    voucher_error = False
    if best_order:
        amount = percent_of(subtotal, Decimal(best_order["discount_percentage"]))
        selected, source = best_order, "ORDER"

    normalized_voucher = (voucher_code or "").strip()
    if normalized_voucher:
        voucher_error = True
        voucher = await promotion_repository.read_a_promotion_by_code(db, normalized_voucher)
        if (
            voucher is None
            or voucher["promotion_status"] == "DISABLED"
            or voucher.get("campaign_status", "ENABLED") == "DISABLED"
        ):
            notice = "Voucher không hợp lệ."
        elif now < voucher["promotion_start_date"]:
            notice = "Voucher chưa đến thời gian hiệu lực."
        elif now >= voucher["promotion_end_date"]:
            notice = "Voucher đã hết hạn."
        elif voucher["promotion_used_amount"] >= voucher["promotion_quantity"]:
            notice = "Voucher đã hết lượt sử dụng."
        elif voucher.get("campaign_remaining_budget") is not None and int(voucher["campaign_remaining_budget"]) <= 0:
            notice = "Chiến dịch của voucher đã hết hạn mức ngân sách."
        elif subtotal < int(voucher["threshold_price"]):
            notice = (
                f"Đơn hàng cần đạt tối thiểu {_format_vnd_plain(int(voucher['threshold_price']))} để dùng voucher."
            )
        else:
            voucher_amount = percent_of(subtotal, Decimal(voucher["discount_percentage"]))
            if not _campaign_can_afford(voucher, voucher_amount, product_spend_by_campaign):
                notice = "Chiến dịch của voucher không đủ hạn mức còn lại cho đơn hàng này."
            else:
                voucher_error = False
                if voucher_amount >= amount:
                    selected, source, amount = voucher, "CODE", voucher_amount
                else:
                    notice = "Khuyến mãi theo hóa đơn giảm nhiều hơn; voucher không được áp dụng."

    return schemas.DiscountQuote(
        subtotal=subtotal,
        product_discount=int(product_discount),
        selected_discount=int(amount),
        selected_source=source,
        selected_promotion_id=selected["promotion_id"] if selected else None,
        selected_promotion_label=_build_selected_promotion_label(
            selected, source, int(amount), normalized_voucher
        ),
        selected_promotion_key=selected["promotion_key"] if selected else None,
        selected_campaign_key=selected.get("campaign_key") if selected else None,
        selected_campaign_id=selected.get("campaign_id") if selected else None,
        notice=notice,
        voucher_error=voucher_error,
    ).model_dump(exclude={"requires_reconfirm"})


async def consume_promotion(db, promotion_key) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Gọi trong transaction tạo đơn; UPDATE giới hạn lượt một cách nguyên tử."""
    return await promotion_repository.update_a_promotion_used_amount_increment(db, promotion_key)


async def consume_campaign_budgets(
    db, campaign_spends: dict[Any, int],
) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Trừ nguyên tử tổng tiền giảm VND (SP + HĐ/Voucher) vào hạn mức của từng chiến dịch trong transaction tạo đơn."""
    positive_spends = [(ck, int(amt)) for ck, amt in campaign_spends.items() if ck is not None and int(amt) > 0]
    if not positive_spends:
        return "CONSUMED"
    any_exhausted = False
    for ck, amt in sorted(positive_spends, key=lambda kv: str(kv[0])):
        outcome = await campaign_repository.update_a_campaign_used_amount_increment(db, ck, amt)
        if not outcome:
            return None
        if outcome == "EXHAUSTED":
            any_exhausted = True
    return "EXHAUSTED" if any_exhausted else "CONSUMED"


async def refund_promotion(db, promotion_key) -> None:
    """Gọi trong transaction hủy đơn (UC-22/UC-24); hoàn cả voucher lẫn ORDER."""
    await promotion_repository.update_a_promotion_used_amount_decrement(db, promotion_key)


async def refund_campaign_budgets(
    db,
    *,
    order_promotion_key: Any = None,
    order_discount_amount: int = 0,
    product_lines: Iterable[tuple[Any, int, int]] = (),
) -> bool:
    """Hoàn lại hạn mức ngân sách VND cho các chiến dịch đã giảm giá trên đơn hàng bị hủy."""
    if not hasattr(db, "exec"):
        return False
    refunds: dict[UUID, int] = defaultdict(int)
    if order_promotion_key is not None and int(order_discount_amount) > 0:
        ck = await promotion_repository.read_a_promotion_campaign_key(db, order_promotion_key)
        if ck is not None:
            refunds[ck] += int(order_discount_amount)

    lines_list = [(pk, int(price), int(qty)) for pk, price, qty in product_lines if pk is not None and int(qty) > 0]
    if lines_list:
        info = await promotion_repository.read_product_promotions_for_refund(
            db, [pk for pk, _, _ in lines_list]
        )
        for pk, unit_price, qty in lines_list:
            if pk not in info:
                continue
            ck, pct = info[pk]
            line_disc = (unit_price - discounted_price(unit_price, pct)) * qty
            if line_disc > 0:
                refunds[ck] += line_disc

    any_refunded = False
    for ck, amt in sorted(refunds.items(), key=lambda kv: str(kv[0])):
        if amt > 0 and await campaign_repository.update_a_campaign_used_amount_decrement(db, ck, amt):
            any_refunded = True
    return any_refunded


def quote_requires_reconfirm(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    """UC-31 E5/AC-10: reconfirm when discount amount *or* source changes."""
    return (
        int(previous.get("selected_discount") or 0) != int(current.get("selected_discount") or 0)
        or (previous.get("selected_source") or "NONE") != (current.get("selected_source") or "NONE")
    )


async def confirm_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    previous_quote: dict[str, Any] | None = None,
    product_lines: Iterable[tuple[Any, ...]] = (),
    now: datetime | None = None,
) -> dict[str, Any]:
    """Re-quote at checkout; if quote changed vs previous display, do not consume."""
    quote = await quote_order_discount(
        db, subtotal, voucher_code=voucher_code, product_lines=product_lines, now=now,
    )
    if previous_quote is not None and quote_requires_reconfirm(previous_quote, quote):
        quote["requires_reconfirm"] = True
        if quote.get("notice") is None and (
            (previous_quote.get("selected_source") or "NONE") != quote["selected_source"]
        ):
            quote["notice"] = (
                "Nguồn mức giảm đã thay đổi; vui lòng xác nhận lại trước khi đặt hàng."
            )
        return quote
    quote["requires_reconfirm"] = False
    return quote
