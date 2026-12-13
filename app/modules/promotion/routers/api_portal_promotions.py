"""API JSON của portal Nhân viên: /api/v1/portal/promotion/promotions/...

UC-28, UC-29, UC-30: kiểm tra form tạo khuyến mãi trước popup xác nhận.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.promotion import errors, schemas
from app.modules.promotion.routers._portal import _NO_STORE, _employee_only, _same_origin
from app.modules.promotion.services import management

router = APIRouter(prefix="/api/v1/portal/promotion/promotions", tags=["promotion"])


@router.post("/validate", name="promotion_validate")
# UC-30 Quản lý voucher — Kiểm tra dữ liệu trước popup xác nhận (specs/use-cases/promotion/UC-30-manage-vouchers.md)
async def promotion_validate(
    session_factory: SessionFactoryDep,
    request: Request,
    body: Annotated[schemas.PromotionForm, Form()],
    _employee=Depends(_employee_only),
):
    """Preflight form validation so invalid values never reach confirmation."""
    if not _same_origin(request):
        return JSONResponse(
            schemas.PromotionFieldErrors(errors={"_form": "Yêu cầu không hợp lệ."}).model_dump(mode="json"),
            status_code=403, headers=_NO_STORE,
        )
    form = body.service_form()
    try:
        if "product_ids" in form:
            previews = await management.product_batch(session_factory, form, save=False)
            return JSONResponse(
                schemas.PromotionBatchPreview(valid=True, products=previews).model_dump(mode="json"),
                headers=_NO_STORE,
            )
        validated = await management.validate_promotion(session_factory, form)
    except errors.ProductConflicts as exc:
        return JSONResponse(
            schemas.PromotionConflicts(conflicts=exc.conflicts).model_dump(mode="json"),
            status_code=409, headers=_NO_STORE,
        )
    except errors.PromotionValidationErrors as exc:
        return JSONResponse(
            schemas.PromotionFieldErrors(errors=exc.errors).model_dump(mode="json"),
            status_code=422, headers=_NO_STORE,
        )
    except errors.PromotionValidationError as exc:
        return JSONResponse(
            schemas.PromotionFieldErrors(errors={exc.field: str(exc)}).model_dump(mode="json"),
            status_code=422, headers=_NO_STORE,
        )
    except (ValueError, KeyError, ArithmeticError) as exc:
        return JSONResponse(
            schemas.PromotionFieldErrors(errors={"_form": str(exc) or "Dữ liệu chưa hợp lệ."}).model_dump(mode="json"),
            status_code=422, headers=_NO_STORE,
        )
    payload: dict[str, object] = {"valid": True}
    if "price_summary" in validated:
        payload["price_summary"] = validated["price_summary"]
    return JSONResponse(
        schemas.PromotionValidation(**payload).model_dump(mode="json", exclude_unset=True), headers=_NO_STORE,
    )
