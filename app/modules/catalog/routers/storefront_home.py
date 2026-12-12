from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response

from app.modules.catalog import schemas
from app.modules.catalog.errors import CatalogError
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.service import CatalogService
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.shared.web.rendering import templates

from ._dependencies import _CatalogServiceDep

router = APIRouter(tags=["catalog:storefront"])


# UC-09 Xem trang chủ — Hiển thị trang chủ và xử lý lỗi tải dữ liệu (specs/use-cases/catalog/UC-09-view-home-page.md)
async def storefront_home(request: Request, catalog: CatalogService) -> Response:
    home_error = None
    try:
        home = await catalog.get_home_page()
    except CatalogError as exc:
        home = schemas.HomePage(categories=HOME_CATEGORY_TILES)
        home_error = exc.message
    return templates.TemplateResponse(
        request,
        "catalog/storefront/home/home.html",
        {"home": home, "home_error": home_error},
        headers={
            "Cache-Control": "private, no-cache",
            "Referrer-Policy": "strict-origin",
            "Vary": "Accept",
        },
    )


@router.get(
    "/", name="root",
    dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)],
)
async def root(request: Request, catalog: _CatalogServiceDep):
    if "text/html" in request.headers.get("accept", ""):
        return await storefront_home(request, catalog)
    return JSONResponse(
        schemas.WelcomeResponse(message="Welcome to the Sobie Swimwear E-commerce API").model_dump(mode="json"),
        headers={"Vary": "Accept"},
    )
