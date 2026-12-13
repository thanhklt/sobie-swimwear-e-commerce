from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, Response

from app.database.dependencies import SessionFactoryDep

from ..services import registration
from .. import schemas
from ..schemas import RegistrationResult
from ._registration import _render_registration, _run_registration
from ._web import _browser_cookie, _home

router = APIRouter(prefix="/register", tags=["identity:registration"])


@router.get("", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 1; 1a (specs/use-cases/identity/UC-01-register-account.md)
async def registration_form(
    request: Request, options: Annotated[schemas.LoginQuery, Query()], session_factory: SessionFactoryDep
) -> Response:
    if request.state.auth_session is not None:
        return _home(request)
    browser = _browser_cookie(request)
    if browser and options.restart != "1":
        return await _run_registration(request, options, browser, lambda browser: registration.get_registration_stage(session_factory, browser))
    return _render_registration(request, options, browser, RegistrationResult())


@router.post("/email", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 2–3; E1, E3 (specs/use-cases/identity/UC-01-register-account.md)
async def request_registration_otp(
    request: Request,
    options: Annotated[schemas.LoginQuery, Query()],
    body: Annotated[schemas.EmailForm, Form()],
    session_factory: SessionFactoryDep,
) -> Response:
    return await _run_registration(
        request,
        options,
        _browser_cookie(request),
        lambda browser: registration.start_email_registration(session_factory, browser, body.email),
    )


@router.post("/otp/resend", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — 4a; E5 (specs/use-cases/identity/UC-01-register-account.md)
async def resend_registration_otp(
    request: Request, options: Annotated[schemas.LoginQuery, Query()], session_factory: SessionFactoryDep
) -> Response:
    return await _run_registration(
        request, options, _browser_cookie(request), lambda browser: registration.resend_email_challenge(session_factory, browser)
    )


@router.post("/otp", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 4–5; E4 (specs/use-cases/identity/UC-01-register-account.md)
async def verify_registration_otp(
    request: Request,
    options: Annotated[schemas.LoginQuery, Query()],
    body: Annotated[schemas.OtpForm, Form()],
    session_factory: SessionFactoryDep,
) -> Response:
    return await _run_registration(
        request,
        options,
        _browser_cookie(request),
        lambda browser: registration.verify_registration_email(session_factory, browser, body.otp),
    )


@router.post("/password", response_class=HTMLResponse)
# UC-01 Đăng ký tài khoản — Main 6–8; E6, E7 (specs/use-cases/identity/UC-01-register-account.md)
async def create_registration_password(
    request: Request,
    options: Annotated[schemas.LoginQuery, Query()],
    body: Annotated[schemas.RegistrationPasswordForm, Form()],
    session_factory: SessionFactoryDep,
) -> Response:
    return await _run_registration(
        request,
        options,
        _browser_cookie(request),
        lambda browser: registration.complete_email_registration(
            session_factory, browser, body.password, body.password_confirmation
        ),
    )
