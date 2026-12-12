"""Phản hồi HTML và HTMX dùng chung cho các trang kho."""

from fastapi import Request
from pydantic import ValidationError
from starlette.responses import RedirectResponse

from app.modules.inventory.errors import InventoryError
from app.shared.web.rendering import templates

_HEADERS = {"Cache-Control": "no-store", "Vary": "HX-Request"}


def _render(request: Request, view: str, context: dict | None = None, *, status: int = 200):
    name = (
        "inventory/portal/_content.html"
        if request.headers.get("HX-Request") == "true"
        else "inventory/portal/_page.html"
    )
    return templates.TemplateResponse(request, name, {"view": view, **(context or {})}, status_code=status, headers=_HEADERS)


def _error(request: Request, exc: InventoryError):
    return _render(request, "error", {"message": exc.message, "errors": exc.field_errors}, status=exc.status_code)


def _validation(exc: ValidationError) -> dict[str, str]:
    return {".".join(map(str, error["loc"])) or "form": error["msg"] for error in exc.errors()}


def _redirect(path: str):
    return RedirectResponse(path, status_code=303, headers=_HEADERS)
