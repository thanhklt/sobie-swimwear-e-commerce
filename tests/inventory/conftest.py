"""Dữ liệu cho các acceptance test Inventory trên PostgreSQL riêng."""

from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from types import SimpleNamespace

import pytest

from app.database import engine as database
from app.main import app


@pytest.fixture
def inventory(pr25, monkeypatch):
    monkeypatch.setattr(database, "session_factory", app.state.shopping_session_factory)
    with ExitStack() as cleanup:
        account_key = pr25.sql("""
            INSERT INTO identity.account (
                account_id, account_role_key, account_email, account_hash_password, account_name,
                account_phone_number, account_date_of_birth, account_house_number, account_ward, account_city
            )
            SELECT 'NV-INVENTORYTEST-19900101-9000', role_key, 'inventory-acceptance@example.com',
                   crypt('test-password', gen_salt('bf', 4)), 'Inventory Test',
                   '0901999000', DATE '1990-01-01', '1', 'Bến Nghé', 'Hồ Chí Minh'
            FROM identity.role WHERE role_code = 'employee'
            RETURNING account_key
        """)[0][0]
        cleanup.callback(pr25.sql, "DELETE FROM identity.account WHERE account_key = $1", account_key)

        def staff_client():
            token = token_urlsafe(24)
            now = datetime.now(UTC)
            pr25.sql("""
                INSERT INTO identity.session (
                    session_account_key, session_token_hash, session_created_at,
                    session_last_seen_at, session_expires_at
                ) VALUES ($1, $2, $3, $3, $4)
            """, account_key, sha256(token.encode()).hexdigest(), now, now + timedelta(minutes=50))
            browser = pr25.client()
            browser.cookies.set("portal_session", token)
            return browser

        def supplier(client):
            response = client.post(
                "/api/v1/inventory/staff/suppliers/new", headers=pr25.origin,
                data={"name": "Nhà cung cấp Inventory Test", "phone_number": "0901234567"},
            )
            assert response.status_code == 303, response.text
            key = pr25.sql("""
                SELECT supplier_key FROM inventory.supplier WHERE supplier_name = 'Nhà cung cấp Inventory Test'
            """)[0][0]
            cleanup.callback(pr25.sql, "DELETE FROM inventory.supplier WHERE supplier_key = $1", key)
            return key

        def receipt(client, supplier_key, variant_key, quantity, unit_price):
            response = client.post(
                "/api/v1/inventory/staff/goods-receipts/new", headers=pr25.origin,
                data={"supplier_key": str(supplier_key), "variant_key": str(variant_key),
                      "quantity": str(quantity), "unit_price": str(unit_price)},
            )
            assert response.status_code == 303, response.text
            path = response.headers["location"]
            cleanup.callback(pr25.sql, "DELETE FROM inventory.goods_receipt WHERE goods_receipt_key::text = $1",
                             path.rsplit("/", 1)[-1])
            return path

        yield SimpleNamespace(
            staff_client=staff_client, supplier=supplier, receipt=receipt, sql=pr25.sql,
            product=pr25.product, origin=pr25.origin, guest=pr25.client,
        )
