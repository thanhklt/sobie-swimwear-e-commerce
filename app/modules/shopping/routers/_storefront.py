"""Phần dùng chung của các router storefront trong shopping."""

from typing import Annotated

from fastapi import Depends

from app.modules.identity import facade as identity_facade
from app.security.session import require_roles

_NO_STORE = {"Cache-Control": "no-store"}
_Customer = Annotated[identity_facade.AuthenticatedSession, Depends(require_roles(identity_facade.Role.CUSTOMER))]
