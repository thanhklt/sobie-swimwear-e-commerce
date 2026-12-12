"""Trang và thao tác quản lý nhà cung cấp (UC-32)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import ValidationError

from app.database.dependencies import SessionFactoryDep
from app.modules.identity.facade import Role
from app.modules.inventory._forms import _read_form
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.routers._portal import _error, _redirect, _render, _validation
from app.modules.inventory.schemas import ConfirmationForm, SupplierForm, SupplierListQuery, SupplierPath
from app.modules.inventory.services import suppliers as supplier_service
from app.security.session import require_roles

_staff = require_roles(Role.EMPLOYEE, login_route="portal_login")
router = APIRouter(prefix="/portal/inventory/suppliers", dependencies=[Depends(_staff)])


@router.get("", name="inventory_suppliers")
async def suppliers(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[SupplierListQuery, Query()],
):
    try:
        context = await supplier_service.list_suppliers(session_factory, q=query.q, page=query.page_number())
        return _render(request, "suppliers", context)
    except InventoryError as exc:
        return _error(request, exc)


@router.get("/new", name="inventory_supplier_new")
async def supplier_new(request: Request):
    return _render(request, "supplier_form", {"supplier": {}, "form": {}})


async def _save_supplier(session_factory, request: Request, path: SupplierPath | None = None):
    raw, supplier = {}, {}
    try:
        key = path.key() if path is not None else None
        if key is not None:
            supplier = await supplier_service.get_supplier(session_factory, key)
        form = await _read_form(request, SupplierForm)
        raw = form.model_dump(exclude_unset=True)
        data = form.to_input()
        await supplier_service.save_supplier(session_factory, data, supplier_key=key)
        return _redirect(router.prefix)
    except ValidationError as exc:
        errors, message, status = _validation(exc), "Dữ liệu nhà cung cấp không hợp lệ", 400
    except InventoryError as exc:
        if exc.status_code == 404:
            return _error(request, exc)
        errors, message, status = exc.field_errors, exc.message, exc.status_code
    return _render(request, "supplier_form", dict(supplier=supplier, form=raw, errors=errors, message=message), status=status)


@router.post("/new", name="inventory_supplier_create")
async def supplier_create(session_factory: SessionFactoryDep, request: Request):
    return await _save_supplier(session_factory, request)


@router.get("/{supplier_key}/edit", name="inventory_supplier_edit")
async def supplier_edit(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[SupplierPath, Path()],
):
    try:
        return _render(request, "supplier_form", {"supplier": await supplier_service.get_supplier(session_factory, path.key()), "form": {}})
    except InventoryError as exc:
        return _error(request, exc)


@router.post("/{supplier_key}/edit", name="inventory_supplier_update")
async def supplier_update(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[SupplierPath, Path()],
):
    return await _save_supplier(session_factory, request, path)


async def _supplier_action(session_factory, request: Request, path: SupplierPath, action):
    try:
        key = path.key()
        form = await _read_form(request, ConfirmationForm)
        form.require_confirmation()
        await action(session_factory, key)
        return _redirect(router.prefix)
    except InventoryError as exc:
        return _error(request, exc)


@router.post("/{supplier_key}/deactivate", name="inventory_supplier_deactivate")
async def supplier_deactivate(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[SupplierPath, Path()],
):
    return await _supplier_action(session_factory, request, path, supplier_service.deactivate_supplier)


@router.post("/{supplier_key}/delete", name="inventory_supplier_delete")
async def supplier_delete(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[SupplierPath, Path()],
):
    return await _supplier_action(session_factory, request, path, supplier_service.delete_supplier)
