"""Tầng Service của module shopping: nghiệp vụ và điều phối transaction.

Service công khai cho module khác:
- Khởi tạo giỏ hàng và danh sách yêu thích của tài khoản Khách hàng.
- Đọc các dòng giỏ của khách (cho ordering khi đặt hàng).
- Xóa các dòng đã đặt khỏi giỏ sau khi tạo đơn.

Chỉ gọi repository của chính module này; dữ liệu module khác lấy qua service của module đó.
"""

import json
from collections.abc import Iterable
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID

from app.database.transaction import transaction
from app.modules.catalog import facade as catalog
from app.modules.catalog.facade import get_cart_variants, get_product_key, get_wishlist_products
from app.modules.promotion import service as promotion_service
from app.modules.shopping import repository
from app.utils import discounted_price

_WISHLIST_PAGE_SIZE = 12

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


# UC-01 Đăng ký tài khoản — Main 7; 1b.4; E6 (specs/use-cases/identity/UC-01-register-account.md)
async def initialize_customer_shopping(db: "AsyncSession", *, account_key: UUID) -> None:
    await repository.insert_cart(db, account_key=account_key)
    await repository.insert_wishlist(db, account_key=account_key)


class CartMergeConflict(Exception):
    """A merge key was already used with a different cart."""


class CartItemRejected(Exception):
    """Biến thể không còn bán hoặc số lượng cộng dồn vượt tồn kho."""

    def __init__(self, message: str, available: int | None = None, in_cart: int = 0):
        super().__init__(message)
        self.available = available
        self.in_cart = in_cart


# UC-18 Quản lý giỏ hàng — Main 2; 2a; E1, E7 (specs/use-cases/shopping/UC-18-manage-cart.md)
async def add_cart_item(session_factory, account_key, variant_key, quantity, guest_quantity):
    async with session_factory() as db, transaction(db):
        cart_key = None
        current = {}
        if account_key is not None:
            cart_key = await repository.lock_cart(db, account_key)
            current = await repository.cart_quantities(db, account_key)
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
            await repository.set_cart_quantity(db, cart_key, variant_key, total)
            current[variant_key] = total
        return {
            "quantity": total,
            "cart_count": await _count_sellable_quantities(db, current, variants) if cart_key is not None else None,
        }


async def _count_sellable_quantities(db, quantities, variants):
    sellable = {key for key in quantities if key in variants and variants[key].sellable}
    stock = await catalog.get_stock(db, sellable) if sellable else {}
    return sum(quantities[key] for key in sellable if stock.get(key, 0) > 0)


async def _get_cart_count(db, account_key: UUID) -> int:
    quantities = await repository.cart_quantities(db, account_key)
    variants = await get_cart_variants(db, quantities) if quantities else {}
    return await _count_sellable_quantities(db, quantities, variants)


async def get_cart_count(session_factory, account_key: UUID) -> int:
    async with session_factory() as db:
        return await _get_cart_count(db, account_key)


async def get_header_counts(session_factory, account_key: UUID) -> dict[str, int]:
    async with session_factory() as db:
        return {
            "cart_count": await _get_cart_count(db, account_key),
            "wishlist_count": await repository.count_wishlist_items(db, account_key),
        }


class WishlistProductNotFound(Exception):
    """Sản phẩm không tồn tại hoặc đã ngừng bán."""


async def is_product_liked(session_factory, account_key: UUID, product_key: UUID) -> bool:
    async with session_factory() as db:
        wishlist_key = await repository.find_wishlist_key(db, account_key)
        return wishlist_key is not None and await repository.wishlist_has_product(
            db, wishlist_key, product_key,
        )


# UC-38 Quản lý danh sách yêu thích — Main 1–2; E1, E2 (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def like_product(session_factory, account_key: UUID, product_id: str) -> dict:
    async with session_factory() as db, transaction(db):
        product_key = await get_product_key(db, product_id)
        if product_key is None:
            raise WishlistProductNotFound
        wishlist_key = await repository.find_wishlist_key(db, account_key)
        if wishlist_key is None:
            raise RuntimeError("Chưa khởi tạo danh sách yêu thích cho tài khoản Khách hàng.")
        await repository.insert_wishlist_item(db, wishlist_key, product_key)
        count = await repository.count_wishlist_items(db, account_key)
    return {"liked": True, "wishlist_count": count}


# UC-38 Quản lý danh sách yêu thích — 1a, 4b (specs/use-cases/shopping/UC-38-manage-wishlist.md)
async def unlike_product(session_factory, account_key: UUID, product_id: str) -> dict:
    async with session_factory() as db, transaction(db):
        product_key = await get_product_key(db, product_id, include_inactive=True)
        if product_key is None:
            count = await repository.count_wishlist_items(db, account_key)
            return {"liked": False, "wishlist_count": count}
        wishlist_key = await repository.find_wishlist_key(db, account_key)
        if wishlist_key is not None:
            await repository.delete_wishlist_item(db, wishlist_key, product_key)
        count = await repository.count_wishlist_items(db, account_key)
    return {"liked": False, "wishlist_count": count}


async def get_wishlist_count(session_factory, account_key: UUID) -> int:
    async with session_factory() as db:
        return await repository.count_wishlist_items(db, account_key)


async def get_wishlist_view(session_factory, account_key: UUID) -> dict:
    async with session_factory() as db:
        product_keys = await repository.list_wishlist_product_keys(db, account_key)
        items = await _wishlist_items(db, product_keys)
    return {"items": items, "wishlist_count": len(items)}


# UC-38 Quản lý danh sách yêu thích — Main 3–5; 1a, 4a, 4b, 4c (specs/use-cases/shopping/UC-38-manage-wishlist.md)
# UC-18 Quản lý giỏ hàng — Main 1a (specs/use-cases/shopping/UC-18-manage-cart.md)
async def get_wishlist_page(session_factory, account_key: UUID, page: int) -> dict:
    async with session_factory() as db:
        product_keys = await repository.list_wishlist_product_keys(db, account_key, newest_first=True)
        total = len(product_keys)
        pages = max(1, (total + _WISHLIST_PAGE_SIZE - 1) // _WISHLIST_PAGE_SIZE)
        page = min(max(1, page), pages)
        start = (page - 1) * _WISHLIST_PAGE_SIZE
        items = await _wishlist_items(db, product_keys[start:start + _WISHLIST_PAGE_SIZE])
        options = await catalog.quick_add_options(
            (item["product_id"] for item in items if item["availability"] == "AVAILABLE"), db=db,
        )
        for item in items:
            item["quick_add"] = options.get(item["product_id"], ())
    return {"items": items, "total": total, "page": page, "pages": pages}


async def _wishlist_items(db, product_keys: list[UUID]) -> list[dict]:
    if not product_keys:
        return []
    products = await get_wishlist_products(db, product_keys)
    priced_keys = [key for key, product in products.items() if product.min_price is not None]
    promotions = await promotion_service.product_promotions_for_products(db, priced_keys) if priced_keys else {}
    items = []
    for key in product_keys:
        row = products.get(key)
        if row is None:
            continue
        promotion = promotions.get(key)
        sale_min_price = (
            discounted_price(row.min_price, promotion["discount_percentage"])
            if row.min_price is not None and promotion else None
        )
        items.append({
            "product_key": str(key),
            "product_id": row.product_id,
            "name": row.product_name,
            "image_url": row.gallery_url,
            "detail_url": None if row.availability == "DISCONTINUED" else f"/products/{row.product_id}",
            "availability": row.availability,
            "min_price": row.min_price,
            "has_price_range": row.has_price_range,
            "sale_min_price": sale_min_price,
        })
    return items


# UC-18 Quản lý giỏ hàng — Luồng 2b–2d, kiểm tra tồn và gộp giỏ (specs/use-cases/shopping/UC-18-manage-cart.md)
async def merge_guest_cart(session_factory, account_key, merge_key, quantities):
    normalized = sorted((str(key), quantity) for key, quantity in quantities.items())
    payload_hash = sha256(json.dumps(normalized).encode()).hexdigest()
    async with session_factory() as db, transaction(db):
        cart_key = await repository.lock_cart(db, account_key)
        previous = await repository.find_cart_merge(db, cart_key, merge_key)
        if previous is not None:
            if previous.payload_hash != payload_hash:
                raise CartMergeConflict
            return previous.result

        current = await repository.cart_quantities(db, account_key)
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
            await repository.set_cart_quantity(db, cart_key, variant_key, total)
            status = "unavailable" if unavailable else "limited" if total < old + quantity else "merged"
            result.append({
                "variant_key": str(variant_key), "sku": variant.variant_id,
                "quantity": total, "added": max(0, total - old),
                "status": status,
            })
        merged = {"items": result}
        await repository.record_cart_merge(db, cart_key, merge_key, payload_hash, merged)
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
    promotions = await promotion_service.product_promotions_for_products(
        db, {variant.variant_product_key for variant in variants.values()},
    )
    # Chỉ đọc để hiển thị, không khóa dòng tồn kho (route xem giỏ khách vãng lai là công khai).
    stock = await catalog.get_stock(db, variants)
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
            "discount_percentage": str(percentage) if percentage is not None else None,
            "sellable": bool(variant.sellable),
            "in_stock": stock.get(key, 0) > 0,
            "available": stock.get(key, 0),
            "image_url": getattr(variant, "image_url", None),
        })
    return items


async def get_checkout_items(db, account_key):
    return await _cart_lines(db, await repository.cart_quantities(db, account_key))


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
        cart_key = await repository.lock_cart(db, account_key)
        current = await repository.cart_quantities(db, account_key)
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
        await repository.set_cart_quantity(db, cart_key, variant_key, quantity)
        current = await repository.cart_quantities(db, account_key)
        return {
            "cart_count": await _count_sellable_quantities(db, current, variants),
            "quantity": current.get(variant_key, 0),
        }


async def remove_cart_item(session_factory, account_key, variant_key):
    return await set_cart_item_quantity(session_factory, account_key, variant_key, 0)


async def remove_ordered_variants(db, account_key, variant_keys) -> None:
    cart_key = await repository.lock_cart(db, account_key)
    await repository.delete_cart_variants(db, cart_key, variant_keys)


async def list_cart_variant_quantities(db, account_key, *, for_update: bool = False) -> dict[UUID, int]:
    if for_update:
        # Đặt hàng giữ cùng thứ tự khóa giỏ trước tồn kho như thêm/sửa giỏ.
        await repository.lock_cart(db, account_key)
    return await repository.cart_quantities(db, account_key)
