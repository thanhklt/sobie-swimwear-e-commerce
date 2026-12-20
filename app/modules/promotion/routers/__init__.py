"""Gom router của module promotion; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import api_portal_campaigns, api_portal_promotions, portal_campaigns, portal_promotions

router = APIRouter()
for sub in (portal_promotions, api_portal_promotions, portal_campaigns, api_portal_campaigns):
    router.include_router(sub.router)
