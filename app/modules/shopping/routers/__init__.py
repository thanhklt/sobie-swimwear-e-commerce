"""Gom router của module shopping; chỉ app/main.py import file này."""

from fastapi import APIRouter

from . import api_storefront_carts, api_storefront_wishlists, storefront_wishlists

router = APIRouter()
for sub in (api_storefront_carts, storefront_wishlists, api_storefront_wishlists):
    router.include_router(sub.router)
