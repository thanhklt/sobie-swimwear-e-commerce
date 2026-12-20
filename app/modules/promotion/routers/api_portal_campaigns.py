"""API JSON của portal Nhân viên: /api/v1/portal/promotion/campaigns/...

Kiểm tra form tạo chiến dịch trước popup xác nhận.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.promotion import errors, schemas
from app.modules.promotion.routers._portal import _NO_STORE, _employee_only, _same_origin
from app.modules.promotion.services import campaigns as campaign_service

router = APIRouter(prefix="/api/v1/portal/promotion/campaigns", tags=["promotion"])


@router.post("/validate", name="campaign_validate")
# UC-28/29/30 — Kiểm tra dữ liệu chiến dịch trước popup xác nhận (specs/use-cases/promotion/)
async def campaign_validate(
    session_factory: SessionFactoryDep,
    request: Request,
    body: Annotated[schemas.CampaignForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return JSONResponse(
            schemas.PromotionFieldErrors(errors={"_form": "Yêu cầu không hợp lệ."}).model_dump(mode="json"),
            status_code=403, headers=_NO_STORE,
        )
    try:
        await campaign_service.validate_campaign(session_factory, body.service_form())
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
    return JSONResponse(schemas.CampaignValidation(valid=True).model_dump(mode="json"), headers=_NO_STORE)
