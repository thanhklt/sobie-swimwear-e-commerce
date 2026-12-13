"""Trang xem tồn kho (UC-39)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.database.dependencies import SessionFactoryDep
from app.modules.identity.facade import Role
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.routers._portal import _error, _render
from app.modules.inventory.schemas import StockQuery
from app.modules.inventory.services import stock as stock_service
from app.security.session import require_roles

_staff = require_roles(Role.EMPLOYEE, login_route="portal_login")
router = APIRouter(prefix="/portal/inventory/stock", dependencies=[Depends(_staff)])


@router.get("", name="inventory_stock")
# UC-39 Xem tồn kho — Tải danh sách tồn kho theo bộ lọc (specs/use-cases/inventory/UC-39-view-stock.md)
async def stock(session_factory: SessionFactoryDep, request: Request, query: Annotated[StockQuery, Query()]):
    # Preserve existing bookmarked variant filters. A fresh visit opens the product view.
    if not query.model_fields_set:
        query.mode = "products"
    try:
        return _render(request, "stock", await stock_service.list_stock(session_factory, **query.model_dump()))
    except InventoryError as exc:
        return _error(request, exc)
