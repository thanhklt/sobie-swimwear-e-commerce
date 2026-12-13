"""JSON cho JS storefront: /api/v1/storefront/ordering/... (UC-31 xem trước ưu đãi)."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.ordering.routers._storefront import _NO_STORE, _require_customer
from app.modules.ordering.schemas import DiscountPreview, DiscountPreviewForm
from app.modules.ordering.services import checkout
from app.modules.shopping import facade as shopping_facade
from app.shared.web.schemas import ErrorMessage

router = APIRouter(prefix="/api/v1/storefront/ordering", tags=["ordering"])


# UC-31 Áp dụng khuyến mãi — xem trước trên ngăn giỏ và checkout
@router.post("/discount-preview", name="ordering_discount_preview")
async def discount_preview(
    session_factory: SessionFactoryDep,
    request: Request,
    form: Annotated[DiscountPreviewForm, Form()],
):
    actor = _require_customer(request)
    guest_quantities = None
    if actor is None:
        try:
            media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
            if media_type != "application/x-www-form-urlencoded":
                raise ValueError
            guest_quantities = shopping_facade.normalize_guest_quantities(form.guest_items())
        except ValueError:
            return JSONResponse(
                ErrorMessage(message="Dữ liệu giỏ hàng không hợp lệ.").model_dump(mode="json"),
                status_code=400, headers=_NO_STORE,
            )
    quote = await checkout.preview_cart_discount(
        session_factory, actor.account_key if actor else None,
        voucher_code=form.voucher_value(), guest_quantities=guest_quantities,
    )
    preview = DiscountPreview(
        subtotal=quote["subtotal"],
        quote_token=quote["quote_token"],
        original_subtotal=quote["original_subtotal"],
        product_discount=quote["product_discount"],
        has_blocked_lines=quote["has_blocked_lines"],
        shipping_fee=quote["shipping_fee"],
        discount_amount=quote["discount_amount"],
        selected_source=quote["selected_source"],
        discount_label=quote["discount_label"],
        discount_notice=quote["discount_notice"],
        total_price=quote["total_price"],
        voucher_code=quote["voucher_code"],
        cart_count=quote["item_count"],
        items=quote["lines"],
    )
    return JSONResponse(preview.model_dump(mode="json"), headers=_NO_STORE)
