"""Gom router của module reporting; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import portal_dashboard, portal_statistics

router = APIRouter()
router.include_router(portal_dashboard.router)
router.include_router(portal_statistics.router)
