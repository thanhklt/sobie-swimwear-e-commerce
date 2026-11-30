"""Exercise merged catalog routes with TestClient and local fixtures."""
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config.settings import Config
from app.main import app
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import CatalogError, ProductDetail
from app.modules.catalog.service import CatalogService
from app.modules.identity.facade import AuthenticatedSession, Role

CATEGORY_KEY, GENDER_KEY, PRODUCT_KEY = (uuid4() for _ in range(3))
ORIGIN = {"Origin": "https://testserver"}
CATALOG = "/api/v1/catalog"
PRODUCTS = f"{CATALOG}/staff/products"
CREATE = f"{PRODUCTS}/new"
LOGIN = "/api/v1/identity/portal/login"


class FixtureSessions:
    async def authenticate_session(self, token, portal):
        roles = {"employee-fixture": Role.EMPLOYEE, "admin-fixture": Role.ADMIN}
        role = roles.get(token)
        return AuthenticatedSession(uuid4(), uuid4(), role) if role is not None else None


class FixtureRepository(CatalogRepository):
    async def list_taxonomy(self, db, kind):
        return {
            "categories": [{"key": CATEGORY_KEY, "name": "Đồ bơi"}],
            "genders": [{"key": GENDER_KEY, "name": "Nữ"}],
        }.get(kind, [])

    async def search_products(self, db, filters, *, staff=False):
        if staff:
            return []
        return [{
            "product_id": "SP-0001",
            "product_name": "Đồ bơi thử nghiệm",
            "min_price": 300_000,
            "image": None,
        }]


@asynccontextmanager
async def session():
    yield None


class FixtureCatalog(CatalogService):
    def __init__(self):
        super().__init__(session, FixtureRepository())
        self.creates = []

    async def get_product_detail(self, product_id):
        if product_id != "SP-0001":
            return None
        return ProductDetail(
            key=PRODUCT_KEY, product_id=product_id, name="Đồ bơi thử nghiệm",
            description=None, category_key=CATEGORY_KEY, category="Đồ bơi",
            gender="Nữ", traits=(), images=(), variants=(), minimum_price=None,
            maximum_price=None, accessories=(), related=(), size_guide=None, accessory_editorial=None,
        )

    async def create_product(self, body):
        self.creates.append(body)
        return PRODUCT_KEY

    async def delete_product(self, product_key, body):
        raise CatalogError(
            "Chưa hỗ trợ trong phạm vi demo: cần service inventory/ordering/promotion để kiểm tra ràng buộc.",
            503,
        )

    async def get_product_editor(self, product_key):
        if product_key != PRODUCT_KEY:
            raise CatalogError("Không tìm thấy sản phẩm", 404)
        return {
            "product": SimpleNamespace(
                product_key=PRODUCT_KEY, product_id="SP-0001", product_name="Đồ bơi thử nghiệm",
                product_description="", product_category_key=CATEGORY_KEY, product_gender_key=GENDER_KEY,
                product_status="INACTIVE",
            ),
            "gallery": [], "variants": [], "collection_keys": [], "locked": False,
            "taxa": await self._taxonomies(None),
        }


def assert_html(response, status):
    assert response.status_code == status, (response.url, response.status_code)
    assert response.headers["content-type"].startswith("text/html")
    return response.text


def check_storefront(client):
    assert client.get("/").json()["message"]
    home = assert_html(client.get("/", headers={"Accept": "text/html"}), 200)
    assert f'action="{CATALOG}/search"' in home
    assert f'href="{CATALOG}/pages/about"' in home
    assert "Đồ bơi thử nghiệm" in assert_html(client.get("/products/SP-0001"), 200)

    category = f"{CATALOG}/categories/{CATEGORY_KEY}/products"
    result = client.get(category, params={"min_price": 0, "sort": "name_desc", "page": 2})
    assert "/products/SP-0001" in assert_html(result, 200)
    assert result.headers["cache-control"] == "private, no-cache"
    assert_html(client.get(category, params={"gender_key": "bad-uuid"}), 400)
    assert_html(client.get(category, params={"page": "0"}), 400)
    assert_html(client.get(f"{CATALOG}/categories/{uuid4()}/products"), 404)
    assert_html(client.get(f"{CATALOG}/search", params={"q": "Đồ bơi"}), 200)
    assert "Vui lòng nhập từ khóa" in assert_html(client.get(f"{CATALOG}/search?q="), 400)
    assert_html(client.get(f"{CATALOG}/pages/about"), 200)
    assert_html(client.get(f"{CATALOG}/pages/x"), 404)


def check_staff(client, catalog):
    guest = client.get(PRODUCTS)
    assert (guest.status_code, guest.headers["location"]) == (303, LOGIN)
    client.cookies.set("storefront_session", "employee-fixture")
    assert client.get(PRODUCTS).status_code == 303
    unauthorized = client.post(CREATE, headers=ORIGIN, data={"name": "Đồ bơi"})
    assert LOGIN in assert_html(unauthorized, 401)

    client.cookies.set("portal_session", "admin-fixture")
    assert_html(client.get(PRODUCTS), 403)
    client.cookies.set("portal_session", "employee-fixture")
    staff = client.get(PRODUCTS)
    assert_html(staff, 200)
    assert staff.headers["cache-control"] == "no-store" and staff.headers["vary"] == "HX-Request"
    assert_html(client.get(f"{CATALOG}/staff/taxonomy/sizes"), 200)
    assert_html(client.get(f"{CATALOG}/staff/taxonomy/colors"), 404)

    form = {
        "name": "",
        "description": "Cần giữ mô tả này trong form",
        "category_key": str(CATEGORY_KEY),
        "gender_key": str(GENDER_KEY),
    }
    assert client.post(CREATE, data=form).status_code == 403
    assert client.post(CREATE, headers={"Origin": "https://invalid.example"}, data=form).status_code == 403
    invalid = assert_html(client.post(CREATE, headers=ORIGIN, data=form), 400)
    assert "Tên bắt buộc" in invalid and form["description"] in invalid
    assert not catalog.creates

    destination = f"{PRODUCTS}/{PRODUCT_KEY}/edit?saved=1"
    form["name"] = "Đồ bơi"
    redirect = client.post(CREATE, headers=ORIGIN, data=form)
    assert (redirect.status_code, redirect.headers["location"]) == (303, destination)
    htmx = client.post(CREATE, headers={**ORIGIN, "HX-Request": "true"}, data=form)
    assert (htmx.status_code, htmx.headers["hx-redirect"]) == (200, destination)
    assert len(catalog.creates) == 2

    unavailable = client.post(f"{PRODUCTS}/{PRODUCT_KEY}/delete", headers=ORIGIN, data={"confirm": "yes"})
    assert "Chưa hỗ trợ trong phạm vi demo" in assert_html(unavailable, 503)
    removed = f"{PRODUCTS}/{PRODUCT_KEY}/variants/{uuid4()}/status"
    assert client.post(removed, headers=ORIGIN).status_code == 404


def check():
    catalog = FixtureCatalog()
    identity = SimpleNamespace(sessions=FixtureSessions())
    with (
        patch.object(Config, "CATALOG_DEMO", False),
        patch.object(Config, "ALLOWED_ORIGINS", ""),
        patch.dict(app.state._state, {"catalog": catalog, "identity": identity}),
        TestClient(app, base_url="https://testserver", follow_redirects=False) as client,
    ):
        check_storefront(client)
        check_staff(client, catalog)
    print("Main and catalog HTML, validation, portal auth, Origin and HTMX checks passed")


if __name__ == "__main__":
    check()
