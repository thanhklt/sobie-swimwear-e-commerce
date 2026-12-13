"""UC-31: tính, xác nhận, trừ và hoàn lượt khuyến mãi theo hóa đơn / voucher khi đặt hoặc hủy đơn
(ordering gọi qua facade); giá sau khuyến mãi theo sản phẩm (UC-28 AC-1)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Iterable, Literal
from uuid import UUID

from app.modules.catalog import facade as catalog
from app.modules.promotion import schemas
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


async def product_price(db, product_id: str, sell_price: int) -> tuple[int, str | None]:
    product_key = await catalog.active_product_key(db, product_id)
    if product_key is None:
        return sell_price, None
    promotion = await promotion_repository.read_a_promotion_for_product(db, product_key)
    if promotion is None:
        return sell_price, None
    return discounted_price(sell_price, Decimal(promotion["discount_percentage"])), promotion["promotion_id"]


async def product_promotions_for_products(
    db, product_keys: Iterable[UUID],
) -> dict[UUID, dict[str, Any]]:
    return await promotion_repository.read_promotions_for_products(db, product_keys)


async def product_promotion_discount(db, promotion_key) -> Decimal | None:
    """Thông tin dùng để tính đơn giá sau giảm trong snapshot hóa đơn."""
    return await promotion_repository.read_a_product_promotion_discount(db, promotion_key)


async def quote_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    product_lines: Iterable[tuple[int, int, Decimal]] = (), now: datetime | None = None,
) -> dict[str, Any]:
    """UC-31: subtotal đầu vào đã cộng giá sau khuyến mãi sản phẩm.

    product_lines gồm (giá gốc, số lượng, phần trăm giảm) để trả tổng tiền giảm sản phẩm.
    Gọi từ ordering trong transaction cùng tạo đơn và tăng lượt.
    """
    now = now or datetime.now(UTC)
    product_discount = sum(
        (price - discounted_price(price, pct)) * quantity for price, quantity, pct in product_lines
    )
    # Read-only: caller may already hold a transaction (checkout); do not open a nested one.
    orders = await promotion_repository.read_promotions_eligible_for_order(db, subtotal, now)
    best_order = max(
        orders,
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
        if voucher is None or voucher["promotion_status"] == "DISABLED":
            notice = "Voucher không hợp lệ."
        elif now < voucher["promotion_start_date"]:
            notice = "Voucher chưa đến thời gian hiệu lực."
        elif now >= voucher["promotion_end_date"]:
            notice = "Voucher đã hết hạn."
        elif voucher["promotion_used_amount"] >= voucher["promotion_quantity"]:
            notice = "Voucher đã hết lượt sử dụng."
        elif subtotal < int(voucher["threshold_price"]):
            notice = (
                f"Đơn hàng cần đạt tối thiểu {_format_vnd_plain(int(voucher['threshold_price']))} để dùng voucher."
            )
        else:
            voucher_error = False
            voucher_amount = percent_of(subtotal, Decimal(voucher["discount_percentage"]))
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
        notice=notice,
        voucher_error=voucher_error,
    ).model_dump(exclude={"requires_reconfirm"})


async def consume_promotion(db, promotion_key) -> Literal["CONSUMED", "EXHAUSTED"] | None:
    """Gọi trong transaction tạo đơn; UPDATE giới hạn lượt một cách nguyên tử."""
    return await promotion_repository.update_a_promotion_used_amount_increment(db, promotion_key)


async def refund_promotion(db, promotion_key) -> None:
    """Gọi trong transaction hủy đơn (UC-22/UC-24); hoàn cả voucher lẫn ORDER."""
    await promotion_repository.update_a_promotion_used_amount_decrement(db, promotion_key)


def quote_requires_reconfirm(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    """UC-31 E5/AC-10: reconfirm when discount amount *or* source changes."""
    return (
        int(previous.get("selected_discount") or 0) != int(current.get("selected_discount") or 0)
        or (previous.get("selected_source") or "NONE") != (current.get("selected_source") or "NONE")
    )


async def confirm_order_discount(
    db, subtotal: int, *, voucher_code: str | None = None,
    previous_quote: dict[str, Any] | None = None,
    product_lines: Iterable[tuple[int, int, Decimal]] = (),
    now: datetime | None = None,
) -> dict[str, Any]:
    """Re-quote at checkout; if quote changed vs previous display, do not consume.

    Ordering phải gọi hàm này trong cùng transaction với tạo đơn, rồi
    `consume_promotion` khi `requires_reconfirm` là False và có `selected_promotion_key`.
    """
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
