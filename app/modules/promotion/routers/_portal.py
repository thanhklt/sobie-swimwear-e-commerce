"""Phần dùng chung của các router portal trong promotion (trang quản lý và API kiểm tra form)."""

from fastapi import Request

from app.modules.identity.facade import Role
from app.security.origin import has_allowed_origin
from app.security.session import require_roles

_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}
_employee_only = require_roles(Role.EMPLOYEE, login_route="portal_login")


async def _db():
    from app.database.engine import session_factory

    async with session_factory() as db:
        yield db


def _same_origin(request: Request) -> bool:
    return has_allowed_origin(request)
