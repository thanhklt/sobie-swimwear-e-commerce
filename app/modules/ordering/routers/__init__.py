"""Gom router của module ordering; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import api_storefront_discount_preview, portal_invoices, portal_orders, storefront_checkout, storefront_orders

router = APIRouter()
for sub in (storefront_checkout, storefront_orders, portal_orders, portal_invoices, api_storefront_discount_preview):
    router.include_router(sub.router)
