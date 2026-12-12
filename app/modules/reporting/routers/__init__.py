"""Gom router của module reporting; chỉ app/main.py import file này."""

from fastapi import APIRouter

from app.modules.reporting.router import router as _router_0

router = APIRouter()
router.include_router(_router_0)
