from fastapi import APIRouter, Request
from fastapi.responses import Response

from ._auth import _logout
from ._web import _SessionServiceDep

router = APIRouter(prefix="/logout", tags=["identity:auth"])


@router.post("", name="storefront_logout")
async def logout(request: Request, sessions: _SessionServiceDep) -> Response:
    return await _logout(request, sessions)
