from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep

from ..services import google
from .. import schemas
from ._registration import _run_registration
from ._web import _browser_cookie, _redirect, _requested_return_url

router = APIRouter(prefix="/login/google", tags=["identity:registration"])


@router.get("", response_class=HTMLResponse)
# UC-01 1b.1; UC-02 1a, 1c, 1e — Khởi tạo luồng Google và giữ đích quay lại hợp lệ.
async def start_google_registration(
    request: Request, options: Annotated[schemas.LoginQuery, Query()], session_factory: SessionFactoryDep
) -> Response:
    return_url = _requested_return_url(request, options.return_url)
    if return_url and request.state.auth_session is not None:
        return _redirect(return_url)
    return await _run_registration(
        request,
        options,
        _browser_cookie(request),
        lambda browser: google.begin_google_registration(
            session_factory, browser, return_url=return_url, login=options.login == "1"
        ),
        create_browser=True,
        login=options.login == "1",
    )


@router.get("/callback", response_class=HTMLResponse)
# UC-01 1b.2–5, E1, E6, E8; UC-02 1a, 1c, 1d, E6 — Nhận callback và đặt cookie phiên storefront.
async def google_registration_callback(
    request: Request, options: Annotated[schemas.CallbackQuery, Query()], session_factory: SessionFactoryDep
) -> Response:
    state, code, error = options.parameters()
    return await _run_registration(
        request,
        options,
        _browser_cookie(request),
        lambda browser: google.complete_google_registration(
            session_factory, browser, state=state, code=code, provider_error=error
        ),
    )
