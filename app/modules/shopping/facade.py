"""Cửa công khai của shopping cho các module khác."""

from collections.abc import Iterable
from uuid import UUID

from fastapi import Request
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database.dependencies import SessionFactoryDep
from app.modules.identity.facade import Role

from .services import carts, customer_setup, header_counts, wishlists

__all__ = (
    "get_checkout_items",
    "get_guest_cart_items",
    "initialize_customer_shopping",
    "is_product_liked",
    "list_cart_variant_quantities",
    "load_header_counts",
    "normalize_guest_quantities",
    "remove_ordered_variants",
    "summarize_cart_lines",
)


async def initialize_customer_shopping(db: AsyncSession, *, account_key: UUID) -> None:
    await customer_setup.initialize_customer_shopping(db, account_key=account_key)


async def is_product_liked(session_factory, account_key: UUID, product_key: UUID) -> bool:
    return await wishlists.is_product_liked(session_factory, account_key, product_key)


async def get_checkout_items(db: AsyncSession, account_key: UUID):
    return await carts.get_checkout_items(db, account_key)


async def get_guest_cart_items(db: AsyncSession, quantities: dict[UUID, int]):
    return await carts._cart_lines(db, quantities)


def normalize_guest_quantities(items: Iterable[tuple[UUID, int]]) -> dict[UUID, int]:
    return carts.normalize_guest_quantities(items)


async def list_cart_variant_quantities(
    db: AsyncSession, account_key: UUID, *, for_update: bool = False,
) -> dict[UUID, int]:
    return await carts.list_cart_variant_quantities(db, account_key, for_update=for_update)


async def remove_ordered_variants(db: AsyncSession, account_key: UUID, variant_keys: Iterable[UUID]) -> None:
    await carts.remove_ordered_variants(db, account_key, variant_keys)


def summarize_cart_lines(lines: list[dict]) -> dict:
    return carts.summarize_cart_lines(lines)


async def load_header_counts(request: Request, session_factory: SessionFactoryDep) -> None:
    if hasattr(request.state, "header_counts"):
        return

    request.state.header_counts = {"cart_count": 0, "wishlist_count": 0}
    actor = getattr(request.state, "auth_session", None)
    if (
        actor is not None
        and actor.role == Role.CUSTOMER
        and "text/html" in request.headers.get("Accept", "").lower()
        and request.headers.get("HX-Request") != "true"
    ):
        request.state.header_counts = await header_counts.get_header_counts(
            session_factory, actor.account_key,
        )
