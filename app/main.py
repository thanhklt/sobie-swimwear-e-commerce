"""Điểm khởi tạo ứng dụng gồm 10 module và đăng ký các router.

Website giả lập vận chuyển chạy từ dự án shipping_mock/.
"""

import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config.settings import Config
from app.database.engine import engine, session_factory
from app.error.handlers import register_error_handlers
from app.modules.catalog.accessory_groups import ACCESSORY_CATEGORY_NAME, ACCESSORY_GROUPS, ACCESSORY_MENU_IMAGE
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.router import CatalogServiceDep, storefront_home
from app.modules.catalog.router import router as catalog_router
from app.modules.catalog.service import CatalogService
from app.modules.catalog.staff_router import router as catalog_staff_router
from app.modules.identity.router import router as identity_router
from app.modules.identity.service import build_identity_services
from app.modules.inventory.router import PREFIX as INVENTORY_PORTAL_PREFIX
from app.modules.inventory.router import router as inventory_router
from app.modules.notification import facade as notification_facade
from app.modules.ordering.cancellation_router import router as ordering_cancellation_router
from app.modules.ordering.invoice_router import router as ordering_invoice_router
from app.modules.ordering.jobs import start_invoice_job
from app.modules.ordering.router import router as ordering_router
from app.modules.promotion.router import router as promotion_router
from app.modules.reporting.jobs import start_top_sellers_job
from app.modules.reporting.router import router as reporting_router
from app.modules.shipping.router import router as shipping_router
from app.modules.shipping.router import SIMULATOR_STATUS_PATH
from app.modules.identity import facade as identity_facade
from app.modules.shopping import facade as shopping_facade
from app.modules.shopping.router import router as shopping_router
from app.redis.engine import close_redis, get_redis
from app.security.session import SessionMiddleware
from app.shared.web.rendering import register_templates, templates

version = "v1"
API_PREFIX = f"/api/{version}"
OPENAPI_TAGS = [
    {"name": "identity:registration", "description": "UC-01 Đăng ký tài khoản (email OTP, Google)."},
    {"name": "identity:auth", "description": "Đăng nhập, đăng xuất storefront và portal."},
    {"name": "identity:account", "description": "Hồ sơ và đổi mật khẩu của khách hàng, nội bộ."},
    {"name": "identity:admin", "description": "Portal: quản lý tài khoản, khách hàng, khóa/mở khóa."},
    {"name": "catalog:storefront", "description": "Storefront: trang chủ, danh mục, tìm kiếm, chi tiết sản phẩm, trang thông tin."},
    {"name": "catalog:staff", "description": "Nhân viên: quản lý sản phẩm, biến thể, giá theo size, phân loại."},
    {"name": "shopping", "description": "Giỏ hàng và danh sách yêu thích."},
    {"name": "ordering", "description": "Checkout và đơn hàng của khách."},
    {"name": "promotion", "description": "Nhân viên: quản lý khuyến mãi và voucher."},
    {"name": "shipping", "description": "Nhân viên: bàn giao đơn cho đơn vị vận chuyển."},
]


@asynccontextmanager
async def life_span(app: FastAPI):
    print("Server is starting")
    invoice_job = start_invoice_job(session_factory)
    top_sellers_job = None
    if Config.TOP_SELLERS_JOB_ENABLED:
        top_sellers_job = start_top_sellers_job(session_factory, get_redis)
    try:
        yield
    finally:
        invoice_job.cancel()
        with suppress(asyncio.CancelledError):
            await invoice_job
        if top_sellers_job is not None:
            top_sellers_job.cancel()
            with suppress(asyncio.CancelledError):
                await top_sellers_job
        await close_redis()
        await engine.dispose()
        print("Shutdown the server")


app = FastAPI(
    title="sobie-swimwear-e-commerce",
    description="Trang web thương mại điện tử bán đồ bơi của sobie",
    version=version,
    lifespan=life_span,
    openapi_tags=OPENAPI_TAGS,
)
app.state.identity = build_identity_services(
    session_factory, redis=get_redis, send_email=notification_facade.send_email
)
app.state.shopping_session_factory = session_factory
app.state.catalog = CatalogService(session_factory)
app.add_middleware(
    SessionMiddleware,
    api_prefix=API_PREFIX,
    origin_exempt_paths={SIMULATOR_STATUS_PATH},
    public_path_prefixes=("/static/",),
    portal_path_prefixes=("/admin", INVENTORY_PORTAL_PREFIX),
)
app_dir = Path(__file__).parent
identity_dir = app_dir / "modules" / "identity"
register_templates("identity", identity_dir / "templates")
register_templates("ordering", app_dir / "modules" / "ordering" / "templates")
register_templates("catalog", app_dir / "modules" / "catalog" / "templates")
register_templates("inventory", app_dir / "modules" / "inventory" / "templates" / "inventory")
register_templates("promotion", app_dir / "modules" / "promotion" / "templates")
register_templates("shipping", app_dir / "modules" / "shipping" / "templates")
register_templates("shopping", app_dir / "modules" / "shopping" / "templates")
register_templates("reporting", app_dir / "modules" / "reporting" / "templates")
templates.env.globals.update(
    accessory_category_name=ACCESSORY_CATEGORY_NAME,
    accessory_groups=tuple(ACCESSORY_GROUPS.values()),
    accessory_menu_image=ACCESSORY_MENU_IMAGE,
    home_category_tiles=HOME_CATEGORY_TILES,
)

app.mount("/static/css", StaticFiles(directory=app_dir / "static" / "css"), name="static_css")
app.mount("/static/js", StaticFiles(directory=app_dir / "static" / "js"), name="static_js")
app.mount("/static/images", StaticFiles(directory=app_dir / "static" / "images"), name="static_images")
app.mount("/static/identity", StaticFiles(directory=identity_dir / "css"), name="identity_css")
app.mount("/static/shared", StaticFiles(directory=app_dir / "shared" / "static"), name="shared_static")
app.include_router(identity_router)
app.include_router(catalog_router)
app.include_router(catalog_staff_router)
app.include_router(inventory_router)
app.include_router(ordering_router)
app.include_router(ordering_cancellation_router)
app.include_router(ordering_invoice_router)
app.include_router(shopping_router)
app.include_router(promotion_router)
app.include_router(shipping_router)
app.include_router(reporting_router)
register_error_handlers(app)


@app.get("/", tags=["catalog:storefront"], dependencies=[Depends(shopping_facade.load_header_counts), Depends(identity_facade.load_account_summary)])
async def root(request: Request, catalog: CatalogServiceDep):
    if "text/html" in request.headers.get("accept", ""):
        return await storefront_home(request, catalog)
    return JSONResponse({"message": "Welcome to the Sobie Swimwear E-commerce API"}, headers={"Vary": "Accept"})
