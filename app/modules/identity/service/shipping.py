"""Service sổ địa chỉ giao hàng (UC-41) — công khai cho ordering checkout."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from app.database.transaction import transaction
from app.modules.identity.exceptions import (
    InvalidShippingAddressError,
    ShippingAddressNotFoundError,
)
from app.modules.identity.repository import shipping as repository
from app.modules.identity.schemas import ShippingAddressCreate, ShippingAddressView
from app.modules.identity.vn_locations import is_valid_city_ward

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession


def _require_address_fields(data: ShippingAddressCreate) -> None:
    fields = {
        "name": data.name,
        "phone": data.phone,
        "house_number": data.house_number,
        "ward": data.ward,
        "city": data.city,
        "country": data.country,
    }
    for key, value in fields.items():
        if not isinstance(value, str) or not value.strip():
            raise InvalidShippingAddressError(key)
    if not is_valid_city_ward(data.city, data.ward):
        raise InvalidShippingAddressError("ward")


def _to_view(row) -> ShippingAddressView:
    return ShippingAddressView(
        shipping_address_key=row.shipping_address_key,
        account_key=row.shipping_address_account_key,
        name=row.shipping_address_name,
        phone=row.shipping_address_phone,
        house_number=row.shipping_address_house_number,
        ward=row.shipping_address_ward,
        city=row.shipping_address_city,
        country=row.shipping_address_country,
        is_default=bool(row.shipping_address_is_default),
    )


async def list_shipping_addresses(
    db: AsyncSession, account_key: UUID
) -> list[ShippingAddressView]:
    rows = await repository.list_shipping_addresses(db, account_key)
    return [_to_view(row) for row in rows]


async def get_default_shipping_address(
    db: AsyncSession, account_key: UUID
) -> ShippingAddressView | None:
    row = await repository.get_default_shipping_address(db, account_key)
    return _to_view(row) if row else None


async def get_shipping_address(
    db: AsyncSession, *, account_key: UUID, address_key: UUID
) -> ShippingAddressView:
    row = await repository.get_shipping_address(
        db, account_key=account_key, address_key=address_key
    )
    if row is None:
        raise ShippingAddressNotFoundError()
    return _to_view(row)


async def add_shipping_address(
    db: AsyncSession, *, account_key: UUID, data: ShippingAddressCreate
) -> ShippingAddressView:
    _require_address_fields(data)
    async with transaction(db):
        count = await repository.count_shipping_addresses(db, account_key)
        is_default = count == 0
        row = await repository.insert_shipping_address(
            db,
            account_key=account_key,
            name=data.name.strip(),
            phone=data.phone.strip(),
            house_number=data.house_number.strip(),
            ward=data.ward.strip(),
            city=data.city.strip(),
            country=data.country.strip(),
            is_default=is_default,
        )
        if is_default:
            await repository.sync_account_address_mirror(
                db,
                account_key=account_key,
                house_number=row.shipping_address_house_number,
                ward=row.shipping_address_ward,
                city=row.shipping_address_city,
                country=row.shipping_address_country,
            )
        address_key = row.shipping_address_key

    loaded = await repository.get_shipping_address(
        db, account_key=account_key, address_key=address_key
    )
    assert loaded is not None
    return _to_view(loaded)


async def update_shipping_address(
    db: AsyncSession,
    *,
    account_key: UUID,
    address_key: UUID,
    data: ShippingAddressCreate,
) -> ShippingAddressView:
    _require_address_fields(data)
    async with transaction(db):
        row = await repository.get_shipping_address(
            db, account_key=account_key, address_key=address_key
        )
        if row is None:
            raise ShippingAddressNotFoundError()
        row = await repository.update_shipping_address_fields(
            db,
            row,
            name=data.name.strip(),
            phone=data.phone.strip(),
            house_number=data.house_number.strip(),
            ward=data.ward.strip(),
            city=data.city.strip(),
            country=data.country.strip(),
        )
        if row.shipping_address_is_default:
            await repository.sync_account_address_mirror(
                db,
                account_key=account_key,
                house_number=row.shipping_address_house_number,
                ward=row.shipping_address_ward,
                city=row.shipping_address_city,
                country=row.shipping_address_country,
            )
        saved_key = row.shipping_address_key

    loaded = await repository.get_shipping_address(
        db, account_key=account_key, address_key=saved_key
    )
    assert loaded is not None
    return _to_view(loaded)


async def set_default_shipping_address(
    db: AsyncSession, *, account_key: UUID, address_key: UUID
) -> ShippingAddressView:
    async with transaction(db):
        row = await repository.get_shipping_address(
            db, account_key=account_key, address_key=address_key
        )
        if row is None:
            raise ShippingAddressNotFoundError()
        if not row.shipping_address_is_default:
            await repository.clear_default_shipping_addresses(db, account_key)
            row = await repository.set_shipping_address_default(db, row)
        await repository.sync_account_address_mirror(
            db,
            account_key=account_key,
            house_number=row.shipping_address_house_number,
            ward=row.shipping_address_ward,
            city=row.shipping_address_city,
            country=row.shipping_address_country,
        )
        saved_key = row.shipping_address_key

    loaded = await repository.get_shipping_address(
        db, account_key=account_key, address_key=saved_key
    )
    assert loaded is not None
    return _to_view(loaded)


async def delete_shipping_address(
    db: AsyncSession, *, account_key: UUID, address_key: UUID
) -> ShippingAddressView | None:
    async with transaction(db):
        row = await repository.get_shipping_address(
            db, account_key=account_key, address_key=address_key
        )
        if row is None:
            raise ShippingAddressNotFoundError()

        was_default = bool(row.shipping_address_is_default)
        await repository.delete_shipping_address(db, row)

        remaining = await repository.list_shipping_addresses(db, account_key)
        if not remaining:
            await repository.sync_account_address_mirror(
                db,
                account_key=account_key,
                house_number="",
                ward="",
                city="",
                country="",
            )
            return None

        if was_default:
            next_default = remaining[0]
            if not next_default.shipping_address_is_default:
                next_default = await repository.set_shipping_address_default(
                    db, next_default
                )
            await repository.sync_account_address_mirror(
                db,
                account_key=account_key,
                house_number=next_default.shipping_address_house_number,
                ward=next_default.shipping_address_ward,
                city=next_default.shipping_address_city,
                country=next_default.shipping_address_country,
            )
            return _to_view(next_default)

        for addr in remaining:
            if addr.shipping_address_is_default:
                return _to_view(addr)
        return _to_view(remaining[0])
