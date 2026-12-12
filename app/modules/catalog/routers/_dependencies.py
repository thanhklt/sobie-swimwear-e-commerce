from typing import Annotated

from fastapi import Depends, Request

from app.modules.catalog.service import CatalogService

_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "strict-origin"}
_CATALOG_CACHE = {"Cache-Control": "private, no-cache"}


async def _get_catalog_service(request: Request) -> CatalogService:
    return request.app.state.catalog


_CatalogServiceDep = Annotated[CatalogService, Depends(_get_catalog_service)]
