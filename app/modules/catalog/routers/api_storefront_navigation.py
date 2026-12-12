from urllib.parse import urlunsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.catalog import schemas
from app.modules.catalog.services import browse as browse_service

from ._headers import _NO_STORE

router = APIRouter(prefix="/api/v1/storefront/catalog/navigation", tags=["catalog:storefront"])


@router.get("")
# UC-10 Xem sản phẩm theo danh mục — Bước 1, tải danh mục theo tên cho menu (specs/use-cases/catalog/UC-10-browse-category.md)
async def storefront_navigation(request: Request, session_factory: SessionFactoryDep) -> JSONResponse:
    groups = await browse_service.get_navigation_groups(session_factory)
    menus: dict[str, list[dict[str, str]]] = {"danh-muc": [], "bo-suu-tap": []}
    search_url = request.url_for("storefront_search")
    for group in groups:
        field = "category" if group.kind == "danh-muc" else "collection"
        url = search_url.include_query_params(**{field: group.name})
        menus[group.kind].append({"name": group.name, "url": urlunsplit(("", "", url.path, url.query, ""))})
    response = schemas.NavigationResponse.model_validate(menus)
    return JSONResponse(response.model_dump(mode="json", by_alias=True), headers=_NO_STORE)
