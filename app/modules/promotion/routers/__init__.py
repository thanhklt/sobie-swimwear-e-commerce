"""Gom router của module promotion; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import api_portal_promotions, portal_promotions

router = APIRouter()
for sub in (portal_promotions, api_portal_promotions):
    router.include_router(sub.router)
