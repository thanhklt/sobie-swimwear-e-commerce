"""Gom router của module shopping; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import api_carts, api_wishlists, storefront_wishlists

router = APIRouter()
for sub in (api_carts, storefront_wishlists, api_wishlists):
    router.include_router(sub.router)
