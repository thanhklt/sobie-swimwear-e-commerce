"""Gom router của module catalog; chỉ app/main.py import file này."""

from fastapi import APIRouter

from app.modules.catalog.router import router as _router_0
from app.modules.catalog.staff_router import router as _router_1

router = APIRouter()
router.include_router(_router_0)
router.include_router(_router_1)
