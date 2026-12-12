from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response

from app.modules.catalog import schemas
from app.modules.catalog.service import CatalogService
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.shared.web.rendering import templates

from ._dependencies import _CatalogServiceDep, _CATALOG_CACHE

router = APIRouter(prefix="/pages", tags=["catalog:storefront"])


async def _render_info_page(
    request: Request, catalog: CatalogService, slug: schemas.InfoPageSlug,
) -> Response:
    is_htmx = request.headers.get("HX-Request") == "true"
    template = "catalog/storefront/pages/_fragment.html" if is_htmx else "catalog/storefront/pages/info_page.html"
    page = await catalog.get_info_page(slug)
    page["template"] = f"catalog/storefront/pages/_{slug.replace('-', '_')}.html"
    return templates.TemplateResponse(
        request,
        template,
        {"page": page, "is_htmx": is_htmx},
        headers=_CATALOG_CACHE | {"Vary": "HX-Request"},
    )


@router.get("/about", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_about(request: Request, catalog: _CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "about")


@router.get("/policy", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_policy(request: Request, catalog: _CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "policy")


@router.get("/faq", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ — Main 1–6; 1a; 6a (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_faq(request: Request, catalog: _CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "faq")


@router.get("/size-guide", response_class=HTMLResponse, dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
# UC-13 Xem trang giới thiệu, chính sách, FAQ, bảng size — trang Bảng size (specs/use-cases/catalog/UC-13-view-info-pages.md)
async def storefront_size_guide(request: Request, catalog: _CatalogServiceDep) -> Response:
    return await _render_info_page(request, catalog, "size-guide")
