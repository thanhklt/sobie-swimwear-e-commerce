"""UC-41 – trang kết quả và mảnh gợi ý tìm kiếm toàn cục của portal."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse

from app.database.dependencies import SessionFactoryDep
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.search.schemas import GlobalSearchQuery
from app.modules.search.services import global_search as search_service
from app.security.session import require_roles
from app.shared.web.rendering import templates

router = APIRouter(prefix="/portal/search", tags=["search"])
Actor = Annotated[AuthenticatedSession, Depends(require_roles(
    Role.EMPLOYEE, Role.ADMIN, login_route="portal_login",
))]
SearchQuery = Annotated[GlobalSearchQuery, Query()]
_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


async def _render(session_factory, request: Request, actor: AuthenticatedSession, q: str, *, suggest: bool):
    if suggest and len(q) < 2:
        return HTMLResponse("", headers=_NO_STORE)
    groups = await search_service.search(session_factory, actor.role, q, limit=5 if suggest else 10)
    return templates.TemplateResponse(
        request=request,
        name="search/portal/search/_suggest.html" if suggest else "search/portal/search/results.html",
        context={"portal_query": q, "groups": groups, "active_nav": "search"},
        headers=_NO_STORE,
    )


# UC-41 – bước 2, 3 (specs/use-cases/search/UC-41-portal-global-search.md)
@router.get("/suggestions", response_class=HTMLResponse, name="portal_search_suggest")
async def search_suggest(session_factory: SessionFactoryDep, request: Request, actor: Actor, query: SearchQuery):
    return await _render(session_factory, request, actor, query.q, suggest=True)


# UC-41 – luồng 1a (specs/use-cases/search/UC-41-portal-global-search.md)
@router.get("", response_class=HTMLResponse, name="portal_search")
async def search_results(session_factory: SessionFactoryDep, request: Request, actor: Actor, query: SearchQuery):
    return await _render(session_factory, request, actor, query.q, suggest=False)
