"""UC-32 AC-13/14: hợp tác lại và chặn yêu cầu lặp."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.inventory import service
from app.shared.web.rendering import register_templates, templates

register_templates("inventory", Path(__file__).resolve().parents[2] / "app/modules/inventory/templates/inventory")


@pytest.mark.parametrize("status", ["INACTIVE", "ACTIVE"])
def test_uc32_ac13_ac14_reactivate_supplier(monkeypatch, status):
    key, db = uuid4(), object()
    supplier = {"supplier_key": key, "supplier_status": status, "supplier_name": "Biển Xanh"}

    @asynccontextmanager
    async def database():
        yield db

    read = AsyncMock(return_value=supplier.copy())
    update = AsyncMock()
    monkeypatch.setattr(service, "_database", database)
    monkeypatch.setattr(service.repository, "get_supplier", read)
    monkeypatch.setattr(service.repository, "reactivate_supplier", update)

    if status == "INACTIVE":
        asyncio.run(service.reactivate_supplier(key))
        update.assert_awaited_once_with(db, key)
    else:
        with pytest.raises(service.InventoryError, match="Nhà cung cấp đang hợp tác") as error:
            asyncio.run(service.reactivate_supplier(key))
        assert error.value.status_code == 409
        update.assert_not_awaited()
    read.assert_awaited_once_with(db, key, lock=True)


@pytest.mark.parametrize("status", ["INACTIVE", "ACTIVE"])
def test_uc32_ac13_ac14_supplier_action_button(status):
    key = uuid4()
    html = templates.env.get_template("inventory/content.html").render(
        view="suppliers", suppliers=[{"supplier_key": key, "supplier_status": status}],
    )
    assert (f"/suppliers/{key}/reactivate" in html) == (status == "INACTIVE")
    assert ("Hợp tác lại" in html) == (status == "INACTIVE")
    assert (f"/suppliers/{key}/deactivate" in html) == (status == "ACTIVE")
