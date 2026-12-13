"""Gom router của module shipping; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import internal_shipping

router = APIRouter()
router.include_router(internal_shipping.router)
