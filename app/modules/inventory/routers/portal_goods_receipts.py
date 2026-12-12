"""Trang và thao tác quản lý phiếu nhập kho (UC-33/34)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import ValidationError

from app.database.dependencies import SessionFactoryDep
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.inventory._forms import _read_form
from app.modules.inventory.errors import InventoryError
from app.modules.inventory.routers._portal import _error, _redirect, _render, _validation
from app.modules.inventory.schemas import ConfirmationForm, ReceiptForm, ReceiptListQuery, ReceiptPath
from app.modules.inventory.services import goods_receipts as receipt_service
from app.security.session import require_roles

_staff = require_roles(Role.EMPLOYEE, login_route="portal_login")
router = APIRouter(prefix="/portal/inventory/goods-receipts", dependencies=[Depends(_staff)])


@router.get("", name="inventory_receipts")
async def receipts(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[ReceiptListQuery, Query()],
):
    try:
        return await _receipt_page(session_factory, request, query, "receipts")
    except InventoryError as exc:
        return _error(request, exc)


async def _receipt_page(
    session_factory,
    request: Request, query: ReceiptListQuery, view: str, context: dict | None = None, *, status: int = 200,
):
    listing = await receipt_service.list_receipts(
        session_factory,
        status=query.status or None, supplier_key=query.supplier_filter(), page=query.page_number(),
    )
    return _render(request, view, {**(context or {}), "receipt_list": listing}, status=status)


@router.get("/new", name="inventory_receipt_new")
async def receipt_new(
    session_factory: SessionFactoryDep,
    request: Request,
    query: Annotated[ReceiptListQuery, Query()],
):
    try:
        context = {"receipt": {}, "lines": [{}], **(await receipt_service.receipt_form_data(session_factory))}
        return await _receipt_page(session_factory, request, query, "receipt_form", context)
    except InventoryError as exc:
        return _error(request, exc)


async def _save_receipt(
    session_factory,
    request: Request, query: ReceiptListQuery, session: AuthenticatedSession, path: ReceiptPath | None = None,
):
    form, lines, context = None, [], {"receipt": {}}
    try:
        key = path.key() if path is not None else None
        if key is not None:
            context = await receipt_service.get_receipt(session_factory, key)
        form = await _read_form(request, ReceiptForm)
        lines = form.rows()
        data = form.to_input(lines)
        receipt = await receipt_service.save_receipt(session_factory, data, session.account_key, receipt_key=key)
        return _receipt_redirect(request, receipt["goods_receipt_key"])
    except ValidationError as exc:
        errors, message, status = _validation(exc), "Dữ liệu phiếu nhập không hợp lệ", 400
    except InventoryError as exc:
        if form is None or not form.model_fields_set:
            return _error(request, exc)
        errors, message, status = exc.field_errors, exc.message, exc.status_code
    try:
        context.update(await receipt_service.receipt_form_data(session_factory))
    except InventoryError:
        context.setdefault("suppliers", [])
        context.setdefault("variants", [])
    raw = form.model_dump(include={"supplier_key"}, exclude_unset=True) if form is not None else {}
    context.update(form=raw, lines=lines, errors=errors, message=message)
    try:
        return await _receipt_page(session_factory, request, query, "receipt_form", context, status=status)
    except InventoryError as exc:
        return _error(request, exc)


def _receipt_redirect(request: Request, key: UUID):
    # Pass the original query string through so the list keeps its filters and pagination.
    query = f"?{request.url.query}" if request.url.query else ""
    return _redirect(f"{router.prefix}/{key}{query}")


@router.post("/new", name="inventory_receipt_create")
async def receipt_create(
    session_factory: SessionFactoryDep,
    request: Request, query: Annotated[ReceiptListQuery, Query()], session: AuthenticatedSession = Depends(_staff),
):
    return await _save_receipt(session_factory, request, query, session)


@router.get("/{receipt_key}", name="inventory_receipt_detail")
async def receipt_detail(
    session_factory: SessionFactoryDep,
    request: Request, path: Annotated[ReceiptPath, Path()], query: Annotated[ReceiptListQuery, Query()],
):
    try:
        context = await receipt_service.get_receipt(session_factory, path.key())
        return await _receipt_page(session_factory, request, query, "receipt_detail", context)
    except InventoryError as exc:
        return _error(request, exc)


@router.post("/{receipt_key}/edit", name="inventory_receipt_update")
async def receipt_update(
    session_factory: SessionFactoryDep,
    request: Request, path: Annotated[ReceiptPath, Path()], query: Annotated[ReceiptListQuery, Query()],
    session: AuthenticatedSession = Depends(_staff),
):
    return await _save_receipt(session_factory, request, query, session, path)


async def _receipt_action(session_factory, request: Request, path: ReceiptPath, action):
    try:
        key = path.key()
        form = await _read_form(request, ConfirmationForm)
        form.require_confirmation()
        await action(session_factory, key)
        return _receipt_redirect(request, key)
    except InventoryError as exc:
        return _error(request, exc)


@router.post("/{receipt_key}/cancel", name="inventory_receipt_cancel")
async def receipt_cancel(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[ReceiptPath, Path()],
):
    return await _receipt_action(session_factory, request, path, receipt_service.cancel_receipt)


@router.post("/{receipt_key}/confirm", name="inventory_receipt_confirm")
# UC-34 Xác nhận phiếu nhập — Nhận yêu cầu xác nhận (specs/use-cases/inventory/UC-34-confirm-goods-receipt.md)
async def receipt_confirm(
    session_factory: SessionFactoryDep,
    request: Request,
    path: Annotated[ReceiptPath, Path()],
):
    return await _receipt_action(session_factory, request, path, receipt_service.confirm_receipt)
