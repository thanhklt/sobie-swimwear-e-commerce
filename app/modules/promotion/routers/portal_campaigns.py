"""Quản trị chiến dịch khuyến mãi trên portal Nhân viên: /portal/promotion/campaigns/...

UC-28, UC-29, UC-30: tạo chiến dịch (khung thời gian + hạn mức VND) và ngừng chiến dịch trước hạn.
"""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Path as PathParam, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.promotion import errors, schemas
from app.modules.promotion.routers._portal import (
    _LIST_PATH, _NO_STORE, _append_query_param, _employee_only, _safe_return_url, _same_origin,
)
from app.modules.promotion.services import campaigns as campaign_service

router = APIRouter(prefix="/portal/promotion/campaigns", tags=["promotion"])


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


@router.post("/new", name="campaign_create")
# UC-28/29/30 — Tạo chiến dịch trước khi thêm chương trình khuyến mãi (specs/use-cases/promotion/)
async def campaign_create(
    session_factory: SessionFactoryDep,
    request: Request,
    body: Annotated[schemas.CampaignForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    try:
        created = await campaign_service.create_campaign(session_factory, body.service_form())
    except errors.PromotionValidationErrors as exc:
        if _wants_json(request):
            return JSONResponse(
                schemas.PromotionFieldErrors(errors=exc.errors).model_dump(mode="json"),
                status_code=422, headers=_NO_STORE,
            )
        message = next(iter(exc.errors.values()), "Dữ liệu chiến dịch chưa hợp lệ.")
        return RedirectResponse(
            f"{_LIST_PATH}?error={quote(message, safe='')}", status_code=303, headers=_NO_STORE,
        )
    except errors.PromotionValidationError as exc:
        if _wants_json(request):
            return JSONResponse(
                schemas.PromotionFieldErrors(errors={exc.field: str(exc)}).model_dump(mode="json"),
                status_code=422, headers=_NO_STORE,
            )
        return RedirectResponse(
            f"{_LIST_PATH}?error={quote(str(exc), safe='')}", status_code=303, headers=_NO_STORE,
        )
    campaign_id = created["campaign_id"]
    notice = quote(f"Đã tạo chiến dịch {campaign_id}. Hãy thêm chương trình khuyến mãi vào chiến dịch.", safe="")
    destination = f"{_LIST_PATH}?campaign={campaign_id}&notice={notice}"
    if _wants_json(request):
        return JSONResponse(
            schemas.CampaignRedirect(redirect=destination, campaign_id=campaign_id).model_dump(mode="json"),
            headers=_NO_STORE,
        )
    return RedirectResponse(destination, status_code=303, headers=_NO_STORE)


@router.post("/{campaign_id}/end", name="campaign_end")
# UC-28/29/30 — Ngừng chiến dịch: ngừng mọi chương trình con đang bật (specs/use-cases/promotion/)
async def campaign_end(
    session_factory: SessionFactoryDep,
    params: Annotated[schemas.CampaignIdParams, PathParam()],
    request: Request,
    form: Annotated[schemas.CampaignEndForm, Form()],
    _employee=Depends(_employee_only),
):
    if not _same_origin(request):
        return HTMLResponse("Yêu cầu không hợp lệ.", status_code=403, headers=_NO_STORE)
    return_to = _safe_return_url(form.return_to_value())
    campaign_id = params.campaign_id.strip().upper()
    if not await campaign_service.end_campaign(session_factory, campaign_id):
        return RedirectResponse(
            _append_query_param(return_to, "error", "Chiến dịch không tồn tại hoặc đã kết thúc."),
            status_code=303, headers=_NO_STORE,
        )
    return RedirectResponse(
        _append_query_param(return_to, "notice", f"Đã ngừng chiến dịch {campaign_id} và các chương trình thuộc chiến dịch."),
        status_code=303, headers=_NO_STORE,
    )
