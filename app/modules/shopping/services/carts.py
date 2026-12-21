"""Use case giỏ hàng (UC-18): thêm, sửa, xóa dòng giỏ, xem giỏ, gộp giỏ khách khi đăng nhập
và các dòng giỏ cho ordering khi đặt hàng.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua facade của module đó.
"""

import json
from collections.abc import Iterable
from hashlib import sha256
from uuid import UUID

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.catalog.facade import get_cart_variants
from app.modules.promotion import facade as promotion_facade
from app.modules.shopping.errors import CartItemRejected, CartMergeConflict
from app.modules.shopping.repository import carts as cart_repository
from app.shared.money import discounted_price


# UC-18 Quản lý giỏ hàng — Main 2; 2a; E1, E7 (specs/use-cases/shopping/UC-18-manage-cart.md)
async def add_cart_item(session_factory, account_key, variant_key, quantity, guest_quantity):
    async with session_factory() as db, transaction(db):
        cart_key = None
        current = {}
        if account_key is not None:
            cart_key = await cart_repository.read_a_cart_for_update(db, account_key)
            current = await cart_repository.read_cart_item_quantities(db, account_key)
        in_cart = guest_quantity if account_key is None else current.get(variant_key, 0)

        variants = await get_cart_variants(db, current.keys() | {variant_key})
        variant = variants.get(variant_key)
        if variant is None or not variant.sellable:
            raise CartItemRejected("Biến thể này không còn được bán.", in_cart=in_cart)

        stock = await catalog.lock_stock(db, [variant_key], mode="share")
        available = stock.get(variant_key, {}).get("quantity", 0)
        total = in_cart + quantity
        if total > available:
            message = f"Chỉ còn {available} sản phẩm" if available else "Tạm hết hàng"
            raise CartItemRejected(message, available, in_cart)

        if cart_key is not None:
            await cart_repository.update_a_cart_item_quantity(db, cart_key, variant_key, total)
            current[variant_key] = total
        return {
            "quantity": total,
            "cart_count": await _count_sellable_quantities(db, current, variants) if cart_key is not None else None,
        }


async def _count_sellable_quantities(db, quantities, variants):
    sellable = {key for key in quantities if key in variants and variants[key].sellable}
    stock = await catalog.get_stock(db, sellable) if sellable else {}
    return sum(quantities[key] for key in sellable if stock.get(key, 0) > 0)


async def get_cart_count(db, account_key: UUID) -> int:
    quantities = await cart_repository.read_cart_item_quantities(db, account_key)
    variants = await get_cart_variants(db, quantities) if quantities else {}
    return await _count_sellable_quantities(db, quantities, variants)


# UC-18 Quản lý giỏ hàng — Luồng 2b–2d, kiểm tra tồn và gộp giỏ (specs/use-cases/shopping/UC-18-manage-cart.md)
async def merge_guest_cart(session_factory, account_key, merge_key, quantities):
    normalized = sorted((str(key), quantity) for key, quantity in quantities.items())
    payload_hash = sha256(json.dumps(normalized).encode()).hexdigest()
    async with session_factory() as db, transaction(db):
        cart_key = await cart_repository.read_a_cart_for_update(db, account_key)
        previous = await cart_repository.read_a_cart_merge(db, cart_key, merge_key)
        if previous is not None:
            if previous.payload_hash != payload_hash:
                raise CartMergeConflict
            return previous.result

        current = await cart_repository.read_cart_item_quantities(db, account_key)
        variants = await get_cart_variants(db, quantities)
        stock = await catalog.lock_stock(db, variants, mode="share")
        result = []
        for variant_key, quantity in quantities.items():
            old = current.get(variant_key, 0)
            available = stock.get(variant_key, {}).get("quantity", 0)
            variant = variants.get(variant_key)
            if variant is None:
                result.append({
                    "variant_key": str(variant_key), "sku": None,
                    "quantity": old, "added": 0, "status": "unavailable",
                })
                continue
            unavailable = not variant.sellable or available <= 0
            total = min(old + quantity, 2_147_483_647 if unavailable else available)
            await cart_repository.update_a_cart_item_quantity(db, cart_key, variant_key, total)
            status = "unavailable" if unavailable else "limited" if total < old + quantity else "merged"
            result.append({
                "variant_key": str(variant_key), "sku": variant.variant_id,
                "quantity": total, "added": max(0, total - old),
                "status": status,
            })
        merged = {"items": result}
        await cart_repository.create_a_cart_merge(db, cart_key, merge_key, payload_hash, merged)
        return merged


def normalize_guest_quantities(items: Iterable[tuple[UUID, int]]) -> dict[UUID, int]:
    quantities: dict[UUID, int] = {}
    for key, quantity in items:
        quantities[key] = min(quantities.get(key, 0) + quantity, 2_147_483_647)
    return quantities


async def _cart_lines(db, quantities: dict[UUID, int]):
    if not quantities:
        return []
    variants = await get_cart_variants(db, quantities)
    if not variants:
        return []
    promotions = await promotion_facade.product_promotions_for_products(
        db, {variant.variant_product_key for variant in variants.values()},
    )
    # Chỉ đọc để hiển thị, không khóa dòng tồn kho (route xem giỏ khách vãng lai là công khai).
    stock = await catalog.get_stock(db, variants)
    promotions = promotion_facade.filter_affordable_product_promotions(
        promotions,
        [
            (variant.variant_product_key, int(variant.variant_sell_price or 0), quantity)
            for key, quantity in quantities.items()
            if (variant := variants.get(key)) is not None
            and bool(variant.sellable)
            and stock.get(key, 0) > 0
        ],
    )
    items = []
    for key, quantity in quantities.items():
        variant = variants.get(key)
        if variant is None:
            continue
        product_key = variant.variant_product_key
        promotion = promotions.get(product_key)
        original_unit_price = int(variant.variant_sell_price or 0)
        percentage = promotion["discount_percentage"] if promotion else None
        unit_price = discounted_price(original_unit_price, percentage) if percentage is not None else original_unit_price
        items.append({
            "variant_key": str(key),
            "product_key": str(product_key),
            "name": variant.product_name,
            "size": variant.size_name,
            "quantity": quantity,
            "original_unit_price": original_unit_price,
            "unit_price": unit_price,
            "line_total": unit_price * quantity,
            "product_promotion_key": str(promotion["promotion_key"]) if promotion else None,
            "product_promotion_id": promotion["promotion_id"] if promotion else None,
            "product_campaign_key": str(promotion["campaign_key"]) if promotion and promotion.get("campaign_key") else None,
            "discount_percentage": str(percentage) if percentage is not None else None,
            "sellable": bool(variant.sellable),
            "in_stock": stock.get(key, 0) > 0,
            "available": stock.get(key, 0),
            "image_url": getattr(variant, "image_url", None),
        })
    return items


async def get_checkout_items(db, account_key):
    return await _cart_lines(db, await cart_repository.read_cart_item_quantities(db, account_key))


def summarize_cart_lines(lines):
    eligible = [line for line in lines if line["sellable"] and line["in_stock"]]
    subtotal = sum(line["line_total"] for line in eligible)
    original_subtotal = sum(line["original_unit_price"] * line["quantity"] for line in eligible)
    return {
        "items": lines,
        "cart_count": sum(line["quantity"] for line in eligible),
        "subtotal": subtotal,
        "original_subtotal": original_subtotal,
        "product_discount": original_subtotal - subtotal,
    }


async def get_cart_view(session_factory, account_key):
    async with session_factory() as db:
        return summarize_cart_lines(await get_checkout_items(db, account_key))


async def get_guest_cart_view(session_factory, items: Iterable[tuple[UUID, int]]):
    quantities = normalize_guest_quantities(items)
    async with session_factory() as db:
        return summarize_cart_lines(await _cart_lines(db, quantities))


# UC-18 Quản lý giỏ hàng — Kiểm tra tồn khi tăng số lượng (specs/use-cases/shopping/UC-18-manage-cart.md)
async def set_cart_item_quantity(session_factory, account_key, variant_key, quantity):
    async with session_factory() as db, transaction(db):
        cart_key = await cart_repository.read_a_cart_for_update(db, account_key)
        current = await cart_repository.read_cart_item_quantities(db, account_key)
        if variant_key not in current and quantity > 0:
            raise CartItemRejected("Không tìm thấy dòng giỏ.")
        variants = await get_cart_variants(db, current) if current else {}
        if quantity > 0:
            variant = variants.get(variant_key)
            if variant is None or not variant.sellable:
                raise CartItemRejected("Biến thể này không còn được bán.")
            if quantity > current[variant_key]:
                stock = await catalog.lock_stock(db, [variant_key], mode="share")
                available = stock.get(variant_key, {}).get("quantity", 0)
                if quantity > available:
                    message = f"Chỉ còn {available} sản phẩm" if available else "Tạm hết hàng"
                    raise CartItemRejected(message, available, current[variant_key])
        await cart_repository.update_a_cart_item_quantity(db, cart_key, variant_key, quantity)
        current = await cart_repository.read_cart_item_quantities(db, account_key)
        return {
            "cart_count": await _count_sellable_quantities(db, current, variants),
            "quantity": current.get(variant_key, 0),
        }


async def remove_cart_item(session_factory, account_key, variant_key):
    return await set_cart_item_quantity(session_factory, account_key, variant_key, 0)


async def remove_ordered_variants(db, account_key, variant_keys) -> None:
    cart_key = await cart_repository.read_a_cart_for_update(db, account_key)
    await cart_repository.delete_cart_items(db, cart_key, variant_keys)


async def list_cart_variant_quantities(db, account_key, *, for_update: bool = False) -> dict[UUID, int]:
    if for_update:
        # Đặt hàng giữ cùng thứ tự khóa giỏ trước tồn kho như thêm/sửa giỏ.
        await cart_repository.read_a_cart_for_update(db, account_key)
    return await cart_repository.read_cart_item_quantities(db, account_key)
