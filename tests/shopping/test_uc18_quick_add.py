import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.modules.identity.services import accounts as identity_accounts
from app.modules.identity.services import sessions as identity_sessions
from app.database.dependencies import get_session_factory
from app.main import app
from app.modules.catalog import cache
from app.modules.catalog.services.lookups import WishlistProduct
from app.modules.catalog.repository import products, taxonomy, storefront as storefront_repository, variants
from app.modules.identity.facade import AuthenticatedSession, Role
from app.modules.promotion.services import discounts as promotion_service
from app.modules.shopping.repository import wishlists as wishlist_repository
from app.modules.shopping.services import header_counts
from app.modules.shopping.services import wishlists as shopping


SEARCH = "/products"
HTML = {"Accept": "text/html"}


@pytest.fixture
def storefront(monkeypatch):
    @asynccontextmanager
    async def sessions():
        yield object()

    category = cache.Taxon(key=uuid4(), name="Đồ bơi")
    gender = cache.Taxon(key=uuid4(), name="Nữ")
    payloads = {cache.TAXA: cache.TAXONOMIES.dump_json(cache.Taxa(
        categories=[category], genders=[gender], sizes=[], collections=[], navigation=(),
    ))}
    redis = SimpleNamespace(get=AsyncMock(side_effect=payloads.get))
    monkeypatch.setattr(cache, "get_redis", lambda: redis)
    monkeypatch.setitem(app.dependency_overrides, get_session_factory, lambda: sessions)

    def product(*sizes):
        variants = [
            cache.CardVariant(variant_key=uuid4(), size_name=name, in_stock=in_stock)
            for name, in_stock in sizes
        ]
        row = cache.Product(
            product_key=uuid4(), product_id="SP-0002", product_name="Đồ bơi", product_description=None,
            product_created_at=datetime.now(UTC), image=None, categories=[category], gender=gender,
            collections=[], size_keys=set(), sellable_size_keys=set(), variants=variants,
            min_price=300_000, max_price=300_000, discount_percent=None, out_of_stock=not any(v.in_stock for v in variants),
        )
        payloads[cache.PRODUCTS] = cache.PRODUCT_LIST.dump_json([row])
        return row

    with TestClient(app, base_url="https://testserver") as client:
        yield client, product


def _option_tags(html):
    return re.findall(r"<button\b[^>]*\bdata-variant-key=\"[^\"]+\"[^>]*>", html)


# UC-18 AC-18: Khung thêm nhanh hiển thị size theo thứ tự và khóa size hết hàng
def test_uc18_ac18_card_quick_add_lists_sizes(storefront):
    client, product = storefront
    row = product(("S", True), ("M", False), ("XL", True))
    response = client.get(SEARCH, headers=HTML | {"HX-Request": "true"})
    assert response.status_code == 200
    assert "data-quick-add>" in response.text
    tags = _option_tags(response.text)
    assert len(tags) == 3
    for tag, variant in zip(tags, row.variants, strict=True):
        assert f'data-size="{variant.size_name}"' in tag
        assert f'data-variant-key="{variant.variant_key}"' in tag
        assert ('data-sold-out aria-disabled="true" disabled' in tag) == (not variant.in_stock)


# UC-18 AC-19: Một biến thể bán được hiển thị một nút thêm vào giỏ hàng
@pytest.mark.parametrize("size", ["OSFA", "35L"])
def test_uc18_ac19_single_variant_single_button(storefront, size):
    client, product = storefront
    product((size, True))
    response = client.get(SEARCH, headers=HTML)
    assert response.status_code == 200
    assert "data-quick-add>" in response.text
    assert len(_option_tags(response.text)) == 1
    (button,) = _option_tags(response.text)
    assert 'quick-add__option--single' in button
    assert "data-size=" not in button
    assert re.search(re.escape(button) + r"\s*Thêm vào giỏ hàng\s*</button>", response.text)


# UC-18 AC-20: Thẻ hết hàng không hiển thị khung thêm nhanh
def test_uc18_ac20_sold_out_card_hides_quick_add(storefront):
    client, product = storefront
    product(("S", False), ("M", False))
    response = client.get(SEARCH, headers=HTML)
    assert response.status_code == 200
    assert "Hết hàng" in response.text
    assert "data-quick-add" not in response.text


# UC-18 AC-21: Thẻ yêu thích và thẻ sản phẩm liên quan dùng chung khung thêm nhanh
def test_uc18_ac21_quick_add_on_wishlist_and_related(storefront, monkeypatch):
    client, product = storefront
    row = product(("M", True), ("L", False))
    parent = SimpleNamespace(
        product_key=uuid4(), product_id="SP-0001", product_name="Đồ bơi khác", product_description=None,
        gender_name=row.gender.name,
        product_gender_key=row.gender.key,
    )
    monkeypatch.setattr(products, "read_a_product", AsyncMock(return_value=parent))
    monkeypatch.setattr(taxonomy, "read_products_taxonomies", AsyncMock(return_value={parent.product_key: [row.categories[0].model_dump()]}))
    monkeypatch.setattr(products, "read_galleries_for_product", AsyncMock(return_value=()))
    monkeypatch.setattr(variants, "read_variants_for_product", AsyncMock(return_value=[]))
    monkeypatch.setattr(storefront_repository, "read_products_related", AsyncMock(return_value=[
        SimpleNamespace(product_id=row.product_id, product_name=row.product_name, gallery_url=None,
                        minimum_price=row.min_price),
    ]))

    customer = AuthenticatedSession(uuid4(), uuid4(), Role.CUSTOMER)
    monkeypatch.setattr(identity_sessions, "authenticate_session", AsyncMock(return_value=customer))
    monkeypatch.setattr(identity_accounts, "get_account_details", AsyncMock(return_value={
        "name": "Khách kiểm thử", "email": "customer@example.com",
    }))
    monkeypatch.setattr(header_counts, "get_header_counts", AsyncMock(return_value={"cart_count": 0, "wishlist_count": 1}))
    monkeypatch.setattr(shopping, "is_product_liked", AsyncMock(return_value=False))
    monkeypatch.setattr(wishlist_repository, "read_wishlist_item_product_keys", AsyncMock(return_value=[row.product_key]))
    monkeypatch.setattr(shopping, "get_wishlist_products", AsyncMock(return_value={
        row.product_key: WishlistProduct(row.product_id, row.product_name, None, "AVAILABLE", row.min_price),
    }))
    monkeypatch.setattr(promotion_service, "product_promotions_for_products", AsyncMock(return_value={}))

    client.cookies.set("storefront_session", "customer")
    wishlist = client.get("/account/wishlist", headers=HTML)
    related = client.get("/products/SP-0001", headers=HTML)
    assert wishlist.status_code == related.status_code == 200
    assert "data-quick-add>" in wishlist.text and "data-quick-add>" in related.text
    tags = _option_tags(wishlist.text)
    assert tags == _option_tags(related.text)
    assert [re.search(r'data-variant-key="([^"]+)"', tag)[1] for tag in tags] == [
        str(variant.variant_key) for variant in row.variants
    ]
