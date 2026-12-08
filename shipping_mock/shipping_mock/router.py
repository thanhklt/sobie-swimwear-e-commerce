"""Public browser routes served by the Shipping Simulator."""

from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .sobie_client import SobieClient, SobieError

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).with_name("templates"))
_NO_STORE = {"Cache-Control": "no-store", "Vary": "Accept", "Referrer-Policy": "strict-origin"}


def _client(request: Request) -> SobieClient:
    return request.app.state.sobie_client


def _wants_json(request: Request) -> bool:
    return "application/json" in request.headers.get("accept", "").lower()


@router.get("/", response_class=HTMLResponse)
async def shipping_simulator(
    request: Request,
    error: str = "",
    q: str = "",
    status: str = "",
    client: SobieClient = Depends(_client),
):
    status_code = 200
    try:
        orders = await client.list_orders(q=q, status=status)
    except SobieError as exc:
        orders = []
        error = str(exc)
        status_code = exc.status_code
    data = {"orders": orders, "q": q, "status": status}
    if _wants_json(request):
        if error:
            data["error"] = error
        return JSONResponse(data, status_code=status_code, headers=_NO_STORE)
    return templates.TemplateResponse(
        request, "shipping.html", {**data, "error": error}, status_code=status_code, headers=_NO_STORE
    )


@router.post("/orders/{order_code}/status")
async def shipping_update_status(
    order_code: str,
    request: Request,
    action: str = Form(""),
    client: SobieClient = Depends(_client),
):
    if request.headers.getlist("origin") != [f"{request.url.scheme}://{request.url.netloc}"]:
        error = "Yêu cầu không hợp lệ."
        if _wants_json(request):
            return JSONResponse({"ok": False, "error": error}, status_code=403, headers=_NO_STORE)
        return HTMLResponse(error, status_code=403, headers=_NO_STORE)
    try:
        order = await client.update_status(order_code, action)
    except SobieError as exc:
        if _wants_json(request):
            return JSONResponse(
                {"ok": False, "error": str(exc), "conflict": exc.conflict},
                status_code=exc.status_code,
                headers=_NO_STORE,
            )
        return RedirectResponse(f"/?{urlencode({'error': str(exc)})}", status_code=303, headers=_NO_STORE)
    if _wants_json(request):
        return JSONResponse({"ok": True, "order": order}, headers=_NO_STORE)
    return RedirectResponse("/", status_code=303, headers=_NO_STORE)
