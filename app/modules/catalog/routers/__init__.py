"""Gom router của module catalog cho app.main."""

from fastapi import APIRouter

from . import (
    api_storefront_navigation,
    portal_products,
    portal_taxonomy,
    storefront_home,
    storefront_pages,
    storefront_products,
)

router = APIRouter()
for sub in (
    storefront_home, api_storefront_navigation, storefront_products, storefront_pages,
    portal_products, portal_taxonomy,
):
    router.include_router(sub.router)
