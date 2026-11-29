"""PostgreSQL fixtures for the PR 25 Catalog and Shopping acceptance tests."""

import asyncio
import json
import os
import re
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from types import SimpleNamespace
from urllib.parse import urlparse
from uuid import uuid4

import asyncpg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel.ext.asyncio.session import AsyncSession


@pytest.fixture
def pr25(monkeypatch):
    from app.main import app
    from app.modules.catalog.service import CatalogService
    from app.modules.identity.service import build_identity_services

    dsn = os.environ.get("UC01_TEST_DATABASE_URL")
    if not dsn or urlparse(dsn).path != "/uc01test":
        pytest.fail("UC01_TEST_DATABASE_URL must point to the dedicated uc01test database.")

    with asyncio.Runner() as runner, ExitStack() as cleanup:
        connection = runner.run(asyncpg.connect(dsn))
        cleanup.callback(lambda: runner.run(connection.close()))
        engine = create_async_engine(dsn.replace("postgresql://", "postgresql+asyncpg://"), poolclass=NullPool)
        cleanup.callback(lambda: runner.run(engine.dispose()))
        sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        monkeypatch.setitem(app.state._state, "catalog", CatalogService(sessions))
        monkeypatch.setitem(app.state._state, "shopping_session_factory", sessions)

        class PasswordAttempts:
            async def count_password_attempt(self, ip_key):
                return 1

        async def send_email(*args):
            pytest.fail("These scenarios should not send email.")

        identity = build_identity_services(
            sessions, challenge_store=PasswordAttempts, send_email=send_email,
        )
        monkeypatch.setitem(app.state._state, "identity", identity)

        def sql(query, *params):
            return runner.run(connection.fetch(query, *params))

        def create_row(insert, params, delete):
            key = sql(insert, *params)[0][0]
            cleanup.callback(sql, delete, key)
            return key

        def taxonomy(table, name):
            rows = sql(f"""
                INSERT INTO catalog.{table} ({table}_name) VALUES ($1)
                ON CONFLICT ({table}_name) DO NOTHING RETURNING {table}_key
            """, name)
            if rows:
                key = rows[0][0]
                cleanup.callback(sql, f"DELETE FROM catalog.{table} WHERE {table}_key = $1", key)
                return key
            return sql(f"SELECT {table}_key FROM catalog.{table} WHERE {table}_name = $1", name)[0][0]

        def next_product_id():
            return sql("""
                SELECT 'SP-' || suffix FROM generate_series(9999, 9000, -1) AS suffix
                WHERE NOT EXISTS (
                    SELECT 1 FROM catalog.product WHERE product_id = 'SP-' || suffix
                ) LIMIT 1
            """)[0][0]

        def product(*, status="ACTIVE", variants=(), images=()):
            product_id = next_product_id()
            name = f"Sobie Test {product_id}"
            description = f"Mô tả chi tiết {product_id}"
            category = taxonomy("category", "Đồ bơi test PR25")
            gender = taxonomy("gender", "Nữ")
            key = create_row("""
                INSERT INTO catalog.product (
                    product_id, product_name, product_description, product_status,
                    product_category_key, product_gender_key
                ) VALUES ($1, $2, $3, $4, $5, $6) RETURNING product_key
            """, (product_id, name, description, status, category, gender),
                "DELETE FROM catalog.product WHERE product_key = $1")
            for order, url in images:
                sql("""
                    INSERT INTO catalog.gallery (gallery_product_key, gallery_order_no, gallery_url)
                    VALUES ($1, $2, $3)
                """, key, order, url)

            sizes = {}
            for index, (label, price, stock, variant_status) in enumerate(variants, 1):
                variant_key = create_row("""
                    INSERT INTO catalog.variant (
                        variant_id, variant_product_key, variant_size_key, variant_sell_price, variant_status
                    ) VALUES ($1, $2, $3, $4, $5) RETURNING variant_key
                """, (f"{product_id}-T{index}", key, taxonomy("size", label), price, variant_status),
                    "DELETE FROM catalog.variant WHERE variant_key = $1")
                sql("INSERT INTO inventory.stock (stock_variant_key, stock_quantity) VALUES ($1, $2)",
                    variant_key, stock)
                cleanup.callback(sql, "DELETE FROM inventory.stock WHERE stock_variant_key = $1", variant_key)
                sizes[label] = variant_key
            return SimpleNamespace(
                id=product_id, key=key, name=name, description=description, sizes=sizes,
                url=f"/products/{product_id}", wishlist_url=f"/api/v1/shopping/wishlist/items/{product_id}",
            )

        def customer():
            account_id = sql("""
                SELECT 'KH-20261129-' || suffix FROM generate_series(9999, 9000, -1) AS suffix
                WHERE NOT EXISTS (
                    SELECT 1 FROM identity.account WHERE account_id = 'KH-20261129-' || suffix
                ) LIMIT 1
            """)[0][0]
            email = f"test-pr25-{uuid4().hex}@example.com"
            password = token_urlsafe(18)
            # Băm bằng pgcrypto như tests/identity/conftest.py để khớp verify_password của app.
            key = create_row("""
                INSERT INTO identity.account (account_id, account_role_key, account_email, account_hash_password)
                SELECT $1, role_key, $2, crypt($3, gen_salt('bf', 4)) FROM identity.role WHERE role_code = 'customer'
                RETURNING account_key
            """, (account_id, email, password), "DELETE FROM identity.account WHERE account_key = $1")
            sql("INSERT INTO shopping.cart (cart_account_key) VALUES ($1)", key)
            sql("INSERT INTO shopping.wishlist (wishlist_account_key) VALUES ($1)", key)
            return SimpleNamespace(key=key, email=email, password=password)

        def client(account=None):
            browser = TestClient(app, base_url="https://testserver", follow_redirects=False)
            cleanup.callback(browser.close)
            if account is not None:
                token = token_urlsafe(32)
                now = datetime.now(UTC)
                sql("""
                    INSERT INTO identity.session (
                        session_account_key, session_token_hash, session_created_at,
                        session_last_seen_at, session_expires_at
                    ) VALUES ($1, $2, $3, $3, $4)
                """, account.key, sha256(token.encode()).hexdigest(), now, now + timedelta(minutes=30))
                browser.cookies.set("storefront_session", token)
            return browser

        def wishlist(account, product):
            return sql("""
                SELECT wishlist_item_key FROM shopping.wishlist_item
                JOIN shopping.wishlist ON wishlist_key = wishlist_item_wishlist_key
                WHERE wishlist_account_key = $1 AND wishlist_item_product_key = $2
            """, account.key, product.key)

        def seed_like(account, product):
            sql("""
                INSERT INTO shopping.wishlist_item (wishlist_item_wishlist_key, wishlist_item_product_key)
                SELECT wishlist_key, $2 FROM shopping.wishlist WHERE wishlist_account_key = $1
            """, account.key, product.key)

        def page_data(response):
            assert response.status_code == 200
            match = re.search(r'<script\b[^>]*\bid="product-data"[^>]*>(.*?)</script>', response.text, re.S)
            assert match is not None
            return json.loads(match[1])

        yield SimpleNamespace(
            sql=sql, product=product, customer=customer, client=client, next_product_id=next_product_id,
            origin={"Origin": "https://testserver"}, wishlist=wishlist, seed_like=seed_like, page_data=page_data,
        )
