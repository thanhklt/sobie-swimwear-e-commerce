"""Gom router của module search; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import portal_search

router = APIRouter()
router.include_router(portal_search.router)
