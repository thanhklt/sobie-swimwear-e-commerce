"""Gom router của module identity; chỉ app/main.py import file này."""

from fastapi import APIRouter

from app.modules.identity.router import router as _router_0

router = APIRouter()
router.include_router(_router_0)
