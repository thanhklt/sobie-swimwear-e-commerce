"""Gom router của module ordering; chỉ app/main.py import file này."""

from fastapi import APIRouter

from app.modules.ordering.router import router as _router_0
from app.modules.ordering.cancellation_router import router as _router_1
from app.modules.ordering.invoice_router import router as _router_2

router = APIRouter()
router.include_router(_router_0)
router.include_router(_router_1)
router.include_router(_router_2)
