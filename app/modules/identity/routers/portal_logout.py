from fastapi import APIRouter, Request
from fastapi.responses import Response

from ._auth import _logout
from ._web import _SessionServiceDep

router = APIRouter(prefix="/portal/identity/logout", tags=["identity:auth"])


@router.post("", name="portal_logout")
async def logout(request: Request, sessions: _SessionServiceDep) -> Response:
    return await _logout(request, sessions)
