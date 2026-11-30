"""Repository sổ địa chỉ giao hàng (UC-41)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import text
from sqlmodel import col, select

from app.modules.identity.models import ShippingAddress

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


async def list_shipping_addresses(
    db: AsyncSession, account_key: UUID
) -> list[ShippingAddress]:
    result = await db.exec(
        select(ShippingAddress)
        .where(ShippingAddress.shipping_address_account_key == account_key)
        .order_by(
            col(ShippingAddress.shipping_address_is_default).desc(),
            col(ShippingAddress.shipping_address_created_at).asc(),
            col(ShippingAddress.shipping_address_key).asc(),
        )
    )
    return list(result.all())


async def get_shipping_address(
    db: AsyncSession, *, account_key: UUID, address_key: UUID
) -> ShippingAddress | None:
    result = await db.exec(
        select(ShippingAddress).where(
            ShippingAddress.shipping_address_key == address_key,
            ShippingAddress.shipping_address_account_key == account_key,
        )
    )
    return result.first()


async def get_default_shipping_address(
    db: AsyncSession, account_key: UUID
) -> ShippingAddress | None:
    result = await db.exec(
        select(ShippingAddress).where(
            ShippingAddress.shipping_address_account_key == account_key,
            col(ShippingAddress.shipping_address_is_default) == True,  # noqa: E712
        )
    )
    return result.first()


async def count_shipping_addresses(db: AsyncSession, account_key: UUID) -> int:
    rows = await list_shipping_addresses(db, account_key)
    return len(rows)


async def insert_shipping_address(
    db: AsyncSession,
    *,
    account_key: UUID,
    name: str,
    phone: str,
    house_number: str,
    ward: str,
    city: str,
    country: str,
    is_default: bool,
) -> ShippingAddress:
    now = datetime.now(UTC)
    row = ShippingAddress(
        shipping_address_account_key=account_key,
        shipping_address_name=name,
        shipping_address_phone=phone,
        shipping_address_house_number=house_number,
        shipping_address_ward=ward,
        shipping_address_city=city,
        shipping_address_country=country,
        shipping_address_is_default=is_default,
        shipping_address_created_at=now,
        shipping_address_updated_at=now,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    return row


async def clear_default_shipping_addresses(db: AsyncSession, account_key: UUID) -> None:
    rows = await list_shipping_addresses(db, account_key)
    now = datetime.now(UTC)
    for row in rows:
        if row.shipping_address_is_default:
            row.shipping_address_is_default = False
            row.shipping_address_updated_at = now
            db.add(row)
    await db.flush()


async def set_shipping_address_default(
    db: AsyncSession, address: ShippingAddress
) -> ShippingAddress:
    now = datetime.now(UTC)
    address.shipping_address_is_default = True
    address.shipping_address_updated_at = now
    db.add(address)
    await db.flush()
    await db.refresh(address)
    return address


async def delete_shipping_address(db: AsyncSession, address: ShippingAddress) -> None:
    await db.delete(address)
    await db.flush()


async def update_shipping_address_fields(
    db: AsyncSession,
    address: ShippingAddress,
    *,
    name: str,
    phone: str,
    house_number: str,
    ward: str,
    city: str,
    country: str,
) -> ShippingAddress:
    now = datetime.now(UTC)
    address.shipping_address_name = name
    address.shipping_address_phone = phone
    address.shipping_address_house_number = house_number
    address.shipping_address_ward = ward
    address.shipping_address_city = city
    address.shipping_address_country = country
    address.shipping_address_updated_at = now
    db.add(address)
    await db.flush()
    await db.refresh(address)
    return address


_UPDATE_ACCOUNT_ADDRESS_MIRROR = text(
    """
    UPDATE identity.account
    SET account_house_number = :house_number,
        account_ward = :ward,
        account_city = :city
    WHERE account_key = :account_key
    """
)


async def sync_account_address_mirror(
    db: AsyncSession,
    *,
    account_key: UUID,
    house_number: str,
    ward: str,
    city: str,
    country: str = "",
) -> None:
    # country vẫn lưu trên shipping_address; account mirror không còn cột country (main).
    await db.exec(
        _UPDATE_ACCOUNT_ADDRESS_MIRROR.bindparams(
            account_key=account_key,
            house_number=house_number,
            ward=ward,
            city=city,
        )
    )
    await db.flush()
