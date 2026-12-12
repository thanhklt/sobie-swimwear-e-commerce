from fastapi import APIRouter, Request
from fastapi.responses import Response

from app.database.dependencies import SessionFactoryDep

from ._auth import _logout

router = APIRouter(prefix="/portal/identity/logout", tags=["identity:auth"])


@router.post("", name="portal_logout")
async def logout(request: Request, session_factory: SessionFactoryDep) -> Response:
    return await _logout(request, session_factory)
