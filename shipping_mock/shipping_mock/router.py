"""Routes web và API nhận vận đơn của GHTK giả lập (shipping_mock)."""

from pathlib import Path
from secrets import compare_digest
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, StringConstraints
from typing import Annotated

from . import store
from .sobie_client import SobieClient, SobieError

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).with_name("templates"))
_NO_STORE = {"Cache-Control": "no-store", "Vary": "Accept", "Referrer-Policy": "strict-origin"}
_bearer = HTTPBearer(auto_error=False)
_OrderCode = Annotated[str, StringConstraints(pattern=r"^[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{8}$")]


class HandoffShipmentRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    order_code: _OrderCode


def _client(request: Request) -> SobieClient:
    return request.app.state.sobie_client


def _db_path(request: Request) -> Path:
    return request.app.state.db_path


def _expected_token(request: Request) -> str:
    return getattr(request.app.state, "shipping_token", "") or ""


def _require_sobie(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    token: str = Depends(_expected_token),
) -> None:
    if not token or credentials is None or not compare_digest(token.encode(), credentials.credentials.encode()):
        raise HTTPException(
            status_code=401,
            detail="Không có quyền truy cập API vận chuyển GHTK.",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


@router.get("/", response_class=HTMLResponse)
async def shipping_simulator(
    request: Request,
    error: str = "",
    q: str = "",
    status: str = "",
    db_path: Path = Depends(_db_path),
):
    orders = store.list_shipments(db_path, q=q, status=status)
    data = {"orders": orders, "q": q, "status": status}
    if _wants_json(request):
        if error:
            data["error"] = error
        return JSONResponse(data, status_code=200, headers=_NO_STORE)
    return templates.TemplateResponse(
        request, "shipping.html", {**data, "error": error}, status_code=200, headers=_NO_STORE
    )


@router.post("/api/shipments", dependencies=[Depends(_require_sobie)])
async def receive_handed_off_shipment(
    payload: HandoffShipmentRequest,
    db_path: Path = Depends(_db_path),
):
    """Nhận đơn bàn giao vận chuyển từ Sobie đẩy sang."""
    shipment = store.upsert_handed_off_shipment(db_path, payload.order_code)
    return JSONResponse({"ok": True, "shipment": shipment}, status_code=201, headers=_NO_STORE)


@router.post("/api/shipments/{order_code}/cancel", dependencies=[Depends(_require_sobie)])
async def receive_cancelled_shipment(
    order_code: _OrderCode,
    db_path: Path = Depends(_db_path),
):
    """Nhận thông báo hủy đơn Chờ lấy hàng từ Sobie."""
    store.cancel_shipment(db_path, order_code)
    return JSONResponse(
        {"ok": True, "order_code": order_code.strip().upper(), "status": "CANCELLED"},
        status_code=200,
        headers=_NO_STORE,
    )


@router.post("/orders/{order_code}/status")
async def shipping_update_status(
    order_code: str,
    request: Request,
    action: str = Form(""),
    client: SobieClient = Depends(_client),
    db_path: Path = Depends(_db_path),
):
    if request.headers.getlist("origin") != [f"{request.url.scheme}://{request.url.netloc}"]:
        error = "Yêu cầu không hợp lệ."
        if _wants_json(request):
            return JSONResponse({"ok": False, "error": error}, status_code=403, headers=_NO_STORE)
        return HTMLResponse(error, status_code=403, headers=_NO_STORE)
    try:
        order = await client.update_status(order_code, action)
    except SobieError as exc:
        if exc.status_code == 409 and exc.conflict and isinstance(exc.conflict.get("status"), str):
            store.apply_shipment_status(
                db_path,
                order_code,
                exc.conflict["status"],
                exc.conflict.get("status_label"),
            )
        if _wants_json(request):
            return JSONResponse(
                {"ok": False, "error": str(exc), "conflict": exc.conflict},
                status_code=exc.status_code,
                headers=_NO_STORE,
            )
        return RedirectResponse(f"/?{urlencode({'error': str(exc)})}", status_code=303, headers=_NO_STORE)
    store.apply_shipment_status(db_path, order["order_code"], order["status"], order["status_label"])
    if _wants_json(request):
        return JSONResponse({"ok": True, "order": order}, headers=_NO_STORE)
    return RedirectResponse("/", status_code=303, headers=_NO_STORE)
