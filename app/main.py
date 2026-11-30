"""Điểm khởi tạo ứng dụng gồm 10 module và đăng ký các router.

Module: identity, catalog, shopping, ordering, payment, promotion, inventory, shipping, reporting, notification.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from app.database.engine import session_factory
<<<<<<< HEAD
=======
from app.modules.catalog.accessory_groups import ACCESSORY_GROUPS, ACCESSORY_MENU_IMAGE
from app.modules.catalog.router import CatalogServiceDep, storefront_home
from app.modules.catalog.router import router as catalog_router
from app.modules.catalog.service import CatalogService
from app.redis.engine import close_redis, get_redis
from app.modules.identity.service import build_identity_services
>>>>>>> 3bd3ecb0a42cdb2b5a9d0e24f1bec09aa393b8e3
from app.error.handlers import register_error_handlers
from app.modules.catalog.router import storefront_home
from app.modules.identity.router import router as identity_router
from app.modules.identity.service import build_identity_services
from app.modules.notification import facade as notification_facade
from app.modules.ordering.router import router as ordering_router
from app.modules.reporting.router import router as reporting_router
from app.modules.shopping.router import router as shopping_router
from app.redis.engine import close_redis, get_redis
from app.security.session import SessionMiddleware
from app.shared.web.rendering import register_templates, templates

version = "v1"
API_PREFIX = f"/api/{version}"


class ProductImages(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


@asynccontextmanager
async def life_span(app: FastAPI):
    print("Server is starting")
    try:
        yield
    finally:
        await close_redis()
        print("Shutdown the server")


app = FastAPI(
    title="sobie-swimwear-e-commerce",
    description="Trang web thương mại điện tử bán đồ bơi của sobie",
    version=version,
    lifespan=life_span,
)
app.state.identity = build_identity_services(
    session_factory, redis=get_redis, send_email=notification_facade.send_email
)
app.state.shopping_session_factory = session_factory
app.state.catalog = CatalogService(session_factory)
app.add_middleware(SessionMiddleware, api_prefix=API_PREFIX, public_path_prefixes=("/static/",))
app_dir = Path(__file__).parent
identity_dir = app_dir / "modules" / "identity"
register_templates("identity", identity_dir / "templates")
register_templates("ordering", app_dir / "modules" / "ordering" / "templates")
register_templates("catalog", app_dir / "modules" / "catalog" / "templates")
templates.env.globals.update(
    accessory_groups=tuple(ACCESSORY_GROUPS.values()),
    accessory_menu_image=ACCESSORY_MENU_IMAGE,
)

app.mount("/static/css", StaticFiles(directory=app_dir / "static" / "css"), name="static_css")
app.mount("/static/js", StaticFiles(directory=app_dir / "static" / "js"), name="static_js")
app.mount("/static/images", StaticFiles(directory=app_dir / "static" / "images"), name="static_images")
app.mount("/static/identity", StaticFiles(directory=identity_dir / "css"), name="identity_css")
app.include_router(identity_router)
app.include_router(catalog_router)
app.include_router(ordering_router)
app.include_router(shopping_router)
app.include_router(reporting_router)
register_error_handlers(app)


@app.get("/")
def root(request: Request, catalog: CatalogServiceDep):
    if "text/html" in request.headers.get("accept", ""):
        return storefront_home(request, catalog)
    return JSONResponse({"message": "Welcome to the Sobie Swimwear E-commerce API"}, headers={"Vary": "Accept"})
