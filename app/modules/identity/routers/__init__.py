from fastapi import APIRouter

from . import (
    portal_account,
    portal_accounts,
    portal_customers,
    portal_employees,
    portal_home,
    portal_login,
    portal_logout,
    portal_password,
    portal_roles,
    storefront_google,
    storefront_login,
    storefront_logout,
    storefront_password,
    storefront_profile,
    storefront_register,
)
from .storefront_profile import storefront_identity_home as storefront_identity_home

router = APIRouter()
for sub in (
    storefront_profile,
    portal_account,
    portal_password,
    portal_login,
    portal_logout,
    storefront_password,
    storefront_login,
    storefront_logout,
    storefront_register,
    storefront_google,
    portal_home,
    portal_roles,
    portal_accounts,
    portal_customers,
    portal_employees,
):
    router.include_router(sub.router)
