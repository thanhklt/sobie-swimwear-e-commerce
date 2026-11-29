"""UC-41 — sổ địa chỉ giao hàng."""

from __future__ import annotations

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from app.modules.identity import service
from app.modules.identity.exceptions import (
    InvalidShippingAddressError,
    ShippingAddressNotFoundError,
)
from app.modules.identity.schemas import ShippingAddressCreate
from tests.identity.conftest import DemoIds


@pytest.mark.asyncio
async def test_uc41_ac1_first_address_is_default(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41 AC-1: địa chỉ đầu tiên thành mặc định (+ mirror account)."""
    addrs = await service.list_shipping_addresses(db, demo.account_key)
    assert len(addrs) == 1
    assert addrs[0].is_default is True
    default = await service.get_default_shipping_address(db, demo.account_key)
    assert default is not None
    assert default.shipping_address_key == addrs[0].shipping_address_key


@pytest.mark.asyncio
async def test_uc41_ac2_second_address_not_default(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41 AC-2: thêm địa chỉ thứ hai không đổi mặc định."""
    first = await service.get_default_shipping_address(db, demo.account_key)
    assert first is not None
    second = await service.add_shipping_address(
        db,
        account_key=demo.account_key,
        data=ShippingAddressCreate(
            name="Nhà 2",
            phone="0900000003",
            house_number="10 Nguyễn Huệ",
            ward="Phường Sài Gòn",
            city="TP. Hồ Chí Minh",
            country="Việt Nam",
        ),
    )
    assert second.is_default is False
    addrs = await service.list_shipping_addresses(db, demo.account_key)
    assert len(addrs) == 2
    default = await service.get_default_shipping_address(db, demo.account_key)
    assert default is not None
    assert default.shipping_address_key == first.shipping_address_key


@pytest.mark.asyncio
async def test_uc41_ac3_set_default_switches(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41 AC-3: đặt B làm mặc định → A mất mặc định; mirror khớp B."""
    first = await service.get_default_shipping_address(db, demo.account_key)
    assert first is not None
    second = await service.add_shipping_address(
        db,
        account_key=demo.account_key,
        data=ShippingAddressCreate(
            name="Công ty",
            phone="0900000003",
            house_number="1 Lê Lợi",
            ward="Phường Diên Hồng",
            city="TP. Hồ Chí Minh",
            country="Việt Nam",
        ),
    )
    updated = await service.set_default_shipping_address(
        db, account_key=demo.account_key, address_key=second.shipping_address_key
    )
    assert updated.is_default is True
    assert updated.shipping_address_key == second.shipping_address_key

    addrs = await service.list_shipping_addresses(db, demo.account_key)
    defaults = [a for a in addrs if a.is_default]
    assert len(defaults) == 1
    assert defaults[0].shipping_address_key == second.shipping_address_key
    assert all(
        not a.is_default
        for a in addrs
        if a.shipping_address_key != second.shipping_address_key
    )


@pytest.mark.asyncio
async def test_uc41_reject_empty_field(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41 E1: thiếu trường bắt buộc → không lưu."""
    with pytest.raises(InvalidShippingAddressError):
        await service.add_shipping_address(
            db,
            account_key=demo.account_key,
            data=ShippingAddressCreate(
                name="A",
                phone="090",
                house_number="",
                ward="P",
                city="C",
                country="Việt Nam",
            ),
        )


@pytest.mark.asyncio
async def test_uc41_set_default_unknown_address(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41 E2: đặt mặc định địa chỉ không thuộc tài khoản → từ chối."""
    from uuid import uuid4

    with pytest.raises(ShippingAddressNotFoundError):
        await service.set_default_shipping_address(
            db, account_key=demo.account_key, address_key=uuid4()
        )


@pytest.mark.asyncio
async def test_uc41_delete_non_default_keeps_default(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41: xóa địa chỉ không mặc định → mặc định còn lại."""
    first = await service.get_default_shipping_address(db, demo.account_key)
    assert first is not None
    second = await service.add_shipping_address(
        db,
        account_key=demo.account_key,
        data=ShippingAddressCreate(
            name="Nhà 2",
            phone="0900000003",
            house_number="10 Nguyễn Huệ",
            ward="Phường Bảy Hiền",
            city="TP. Hồ Chí Minh",
            country="Việt Nam",
        ),
    )
    kept = await service.delete_shipping_address(
        db, account_key=demo.account_key, address_key=second.shipping_address_key
    )
    assert kept is not None
    assert kept.shipping_address_key == first.shipping_address_key
    assert kept.is_default is True
    addrs = await service.list_shipping_addresses(db, demo.account_key)
    assert len(addrs) == 1


@pytest.mark.asyncio
async def test_uc41_delete_default_promotes_remaining(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41: xóa mặc định → địa chỉ còn lại trở thành mặc định."""
    first = await service.get_default_shipping_address(db, demo.account_key)
    assert first is not None
    second = await service.add_shipping_address(
        db,
        account_key=demo.account_key,
        data=ShippingAddressCreate(
            name="Công ty",
            phone="0900000003",
            house_number="1 Lê Lợi",
            ward="Phường Diên Hồng",
            city="TP. Hồ Chí Minh",
            country="Việt Nam",
        ),
    )
    promoted = await service.delete_shipping_address(
        db, account_key=demo.account_key, address_key=first.shipping_address_key
    )
    assert promoted is not None
    assert promoted.shipping_address_key == second.shipping_address_key
    assert promoted.is_default is True


@pytest.mark.asyncio
async def test_uc41_reject_invalid_city_ward(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41: phường không thuộc tỉnh/thành đã chọn → từ chối."""
    with pytest.raises(InvalidShippingAddressError):
        await service.add_shipping_address(
            db,
            account_key=demo.account_key,
            data=ShippingAddressCreate(
                name="A",
                phone="0900000009",
                house_number="1",
                ward="Phường Diên Hồng",
                city="Hà Nội",
                country="Việt Nam",
            ),
        )


@pytest.mark.asyncio
async def test_uc41_update_address_fields(
    db: AsyncSession, demo: DemoIds, reset_addresses: None
) -> None:
    """UC-41: sửa địa chỉ cập nhật các trường và giữ mặc định."""
    first = await service.get_default_shipping_address(db, demo.account_key)
    assert first is not None
    updated = await service.update_shipping_address(
        db,
        account_key=demo.account_key,
        address_key=first.shipping_address_key,
        data=ShippingAddressCreate(
            name="Người nhận mới",
            phone="0911222333",
            house_number="99 Hai Bà Trưng",
            ward="Phường Bảy Hiền",
            city="TP. Hồ Chí Minh",
            country="Việt Nam",
        ),
    )
    assert updated.shipping_address_key == first.shipping_address_key
    assert updated.name == "Người nhận mới"
    assert updated.ward == "Phường Bảy Hiền"
    assert updated.is_default is True
