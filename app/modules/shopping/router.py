"""Tầng Route shopping — UI thử SSR (/dev/shopping).

Router chỉ validate input / gọi service / render Jinja. Không gọi repository.
Adapter seed [GD] cung cấp account demo, giá, tồn, sản phẩm cho đến khi
identity/catalog/inventory có service công khai.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID

from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.shopping import adapters, service
from app.modules.shopping.adapters import DEMO_EMAIL
from app.modules.shopping.exceptions import ShoppingError
from app.modules.shopping.schemas import GuestCartLine
from app.shared.database.engine import session_factory
from app.shared.web.rendering import templates

router = APIRouter(prefix="/dev/shopping", tags=["shopping-dev"])

_SAFE_REDIRECT_PREFIXES = ("/dev/shopping", "/dev/ordering")


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


def _safe_redirect_path(path: str | None, fallback: str) -> str:
    if not path or not path.startswith("/") or path.startswith("//"):
        return fallback
    if not any(path.startswith(prefix) for prefix in _SAFE_REDIRECT_PREFIXES):
        return fallback
    return path


def _with_query(path: str, **extra: str) -> str:
    parts = urlsplit(path)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    params.update({k: v for k, v in extra.items() if v is not None})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment))


def _redirect(path: str, *, ok: str | None = None, error: str | None = None) -> RedirectResponse:
    params = {}
    if ok:
        params["ok"] = ok
    if error:
        params["error"] = error
    qs = f"?{urlencode(params)}" if params else ""
    return RedirectResponse(f"{path}{qs}", status_code=303)


def _flash(request: Request) -> dict[str, str | None]:
    return {
        "flash_ok": request.query_params.get("ok"),
        "flash_error": request.query_params.get("error"),
    }


async def _cart_bundle(db: AsyncSession):
    account_key = await adapters.get_demo_account_key(db)
    cart = await service.get_cart(
        db,
        account_key=account_key,
        availability=adapters.SeedAvailability(db),
        pricing=adapters.SeedPricing(db),
    )
    display = await adapters.cart_line_display(
        db, [line.variant_key for line in cart.lines]
    )
    return cart, display


@router.get("")
async def shopping_home(request: Request, db: DbSession):
    products = await adapters.list_seed_products(db)
    hero = next((p for p in products if p.get("image_url")), products[0] if products else None)
    return templates.TemplateResponse(
        request,
        "shopping/shopping_home.html",
        {
            "title": "Thử shopping",
            "demo_email": DEMO_EMAIL,
            "hero": hero,
            "nav_active": "home",
            **_flash(request),
        },
    )


@router.get("/products")
async def products_listing(request: Request, db: DbSession):
    products = await adapters.list_seed_products(db)
    account_key = await adapters.get_demo_account_key(db)
    wishlist = await service.get_wishlist(
        db,
        account_key=account_key,
        catalog=adapters.SeedProductCatalog(db),
    )
    return templates.TemplateResponse(
        request,
        "shopping/shopping_products.html",
        {
            "title": "Sản phẩm",
            "demo_email": DEMO_EMAIL,
            "products": products,
            "wishlist_keys": {item.product_key for item in wishlist.items},
            "nav_active": "products",
            **_flash(request),
        },
    )


@router.get("/products/{product_key}")
async def product_detail(request: Request, db: DbSession, product_key: UUID):
    product = await adapters.get_product_detail(db, product_key)
    if product is None:
        return _redirect("/dev/shopping/products", error="Không tìm thấy sản phẩm")
    account_key = await adapters.get_demo_account_key(db)
    wishlist = await service.get_wishlist(
        db,
        account_key=account_key,
        catalog=adapters.SeedProductCatalog(db),
    )
    colors = {v["color_name"] for v in product["variants"]}
    return templates.TemplateResponse(
        request,
        "shopping/shopping_product_detail.html",
        {
            "title": product["name"],
            "demo_email": DEMO_EMAIL,
            "product": product,
            "show_color": len(colors) > 1,
            "in_wishlist": product_key in {item.product_key for item in wishlist.items},
            "nav_active": "products",
            **_flash(request),
        },
    )


@router.get("/cart")
async def cart_page():
    """Trang giỏ đầy đủ bỏ — dùng mini-cart drawer."""
    return RedirectResponse("/dev/shopping/products?cart=open", status_code=303)


@router.get("/cart/mini")
async def cart_mini(request: Request, db: DbSession):
    cart, display = await _cart_bundle(db)
    html = templates.env.get_template("shopping/_mini_cart_body.html").render(
        request=request,
        cart=cart,
        display=display,
    )
    subtotal = cart.subtotal if cart else Decimal("0")
    return JSONResponse(
        {
            "html": html,
            "subtotal": int(subtotal),
            "item_count": sum(line.quantity for line in cart.lines) if cart else 0,
        }
    )


@router.get("/badges")
async def shopping_badges(db: DbSession):
    cart, _display = await _cart_bundle(db)
    account_key = await adapters.get_demo_account_key(db)
    wishlist = await service.get_wishlist(
        db,
        account_key=account_key,
        catalog=adapters.SeedProductCatalog(db),
    )
    return JSONResponse(
        {
            "cart_count": sum(line.quantity for line in cart.lines),
            "wishlist_count": wishlist.total_items,
        }
    )


@router.get("/wishlist/mini")
async def wishlist_mini(request: Request, db: DbSession):
    account_key = await adapters.get_demo_account_key(db)
    wishlist = await service.get_wishlist(
        db,
        account_key=account_key,
        catalog=adapters.SeedProductCatalog(db),
    )
    html = templates.env.get_template("shopping/_mini_wishlist_body.html").render(
        request=request,
        wishlist=wishlist,
    )
    return JSONResponse(
        {
            "html": html,
            "count": wishlist.total_items,
        }
    )


@router.post("/cart/add")
async def cart_add(
    db: DbSession,
    variant_key: Annotated[UUID, Form()],
    quantity: Annotated[int, Form()],
    redirect_to: Annotated[str | None, Form()] = None,
    go_checkout: Annotated[str | None, Form()] = None,
):
    fallback = "/dev/shopping/products"
    target = _safe_redirect_path(redirect_to, fallback)
    try:
        account_key = await adapters.get_demo_account_key(db)
        await service.add_item_to_cart(
            db,
            account_key=account_key,
            variant_key=variant_key,
            quantity=quantity,
            availability=adapters.SeedAvailability(db),
        )
        if go_checkout:
            return RedirectResponse("/dev/ordering/checkout", status_code=303)
        if target != fallback:
            return RedirectResponse(
                _with_query(target, cart="open"),
                status_code=303,
            )
        return _redirect(fallback, ok="Đã thêm vào giỏ")
    except ShoppingError as exc:
        return _redirect(target if target != fallback else fallback, error=exc.message)


@router.post("/cart/set-qty")
async def cart_set_qty(
    db: DbSession,
    variant_key: Annotated[UUID, Form()],
    quantity: Annotated[int, Form()],
):
    try:
        account_key = await adapters.get_demo_account_key(db)
        await service.set_cart_item_quantity(
            db,
            account_key=account_key,
            variant_key=variant_key,
            quantity=quantity,
            availability=adapters.SeedAvailability(db),
        )
        return _redirect("/dev/shopping/products?cart=open", ok="Đã cập nhật số lượng")
    except ShoppingError as exc:
        return _redirect("/dev/shopping/products?cart=open", error=exc.message)


@router.post("/cart/remove")
async def cart_remove(
    db: DbSession,
    variant_key: Annotated[UUID, Form()],
):
    try:
        account_key = await adapters.get_demo_account_key(db)
        await service.remove_cart_item(
            db, account_key=account_key, variant_key=variant_key
        )
        return _redirect("/dev/shopping/products?cart=open", ok="Đã xóa dòng giỏ")
    except ShoppingError as exc:
        return _redirect("/dev/shopping/products?cart=open", error=exc.message)


@router.post("/cart/merge")
async def cart_merge(
    db: DbSession,
    merge_id: Annotated[str, Form()],
    guest_json: Annotated[str, Form()],
):
    try:
        raw = json.loads(guest_json)
        guest_lines = [
            GuestCartLine(
                variant_key=UUID(str(item["variant_key"])),
                quantity=int(item["quantity"]),
            )
            for item in raw
        ]
        account_key = await adapters.get_demo_account_key(db)
        await service.merge_guest_cart(
            db,
            account_key=account_key,
            merge_id=merge_id,
            guest_lines=guest_lines,
            availability=adapters.SeedAvailability(db),
        )
        return _redirect(
            "/dev/shopping/products?cart=open",
            ok="Gộp giỏ thành công — localStorage guest sẽ được xóa",
        )
    except (ShoppingError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        message = exc.message if isinstance(exc, ShoppingError) else "Dữ liệu gộp không hợp lệ"
        return _redirect("/dev/shopping/products?cart=open", error=message)


@router.get("/wishlist")
async def wishlist_page():
    """Trang wishlist đầy đủ bỏ — dùng drawer yêu thích."""
    return RedirectResponse(
        "/dev/shopping/products?wishlist=open", status_code=303
    )


@router.post("/wishlist/add")
async def wishlist_add(
    db: DbSession,
    product_key: Annotated[UUID, Form()],
    redirect_to: Annotated[str | None, Form()] = None,
):
    target = _safe_redirect_path(redirect_to, "/dev/shopping/products")
    try:
        account_key = await adapters.get_demo_account_key(db)
        added = await service.add_to_wishlist(
            db,
            account_key=account_key,
            product_key=product_key,
            catalog=adapters.SeedProductCatalog(db),
        )
        msg = "Đã thả tim" if added else "Sản phẩm đã có trong wishlist"
        return _redirect(target, ok=msg)
    except ShoppingError as exc:
        return _redirect(target, error=exc.message)


@router.post("/wishlist/remove")
async def wishlist_remove(
    db: DbSession,
    product_key: Annotated[UUID, Form()],
    redirect_to: Annotated[str | None, Form()] = None,
):
    target = _safe_redirect_path(redirect_to, "/dev/shopping/products")
    try:
        account_key = await adapters.get_demo_account_key(db)
        await service.remove_from_wishlist(
            db, account_key=account_key, product_key=product_key
        )
        return _redirect(target, ok="Đã bỏ tim")
    except ShoppingError as exc:
        return _redirect(target, error=exc.message)
