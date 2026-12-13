"""Gom router của module inventory; chỉ app/main.py import file này."""

from fastapi import APIRouter

from app.modules.inventory.routers.portal_goods_receipts import router as _goods_receipts_router
from app.modules.inventory.routers.portal_stock import router as _stock_router
from app.modules.inventory.routers.portal_suppliers import router as _suppliers_router

router = APIRouter()
router.include_router(_suppliers_router)
router.include_router(_goods_receipts_router)
router.include_router(_stock_router)
