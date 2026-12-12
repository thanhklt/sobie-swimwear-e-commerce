"""Điểm khởi tạo ứng dụng gồm 11 module và đăng ký các router.

Website giả lập vận chuyển chạy từ dự án shipping_mock/.
"""

import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config.settings import Config
from app.database.engine import engine, session_factory
from app.error.handlers import register_error_handlers
from app.modules.catalog.home_sample import HOME_CATEGORY_TILES
from app.modules.catalog.routers import router as catalog_router
from app.modules.catalog.service import CatalogService
from app.modules.identity.routers import router as identity_router
from app.modules.identity.service import build_identity_services
from app.modules.inventory.routers import router as inventory_router
from app.modules.notification import facade as notification_facade
from app.modules.ordering.jobs import start_invoice_job
from app.modules.ordering.routers import router as ordering_router
from app.modules.promotion.routers import router as promotion_router
from app.modules.reporting.jobs import start_top_sellers_job
from app.modules.reporting.routers import router as reporting_router
from app.modules.search.routers import router as search_router
from app.modules.shipping.routers import router as shipping_router
from app.modules.shopping.routers import router as shopping_router
from app.redis.engine import close_redis, get_redis
from app.security.session import SessionMiddleware
from app.shared.web.rendering import register_templates, templates

version = "v1"
# Route máy gọi máy không có Origin (trang giả lập vận chuyển).
SIMULATOR_STATUS_PATH = "/api/v1/internal/shipping/status"
# Prefix portal cũ, chỉ giữ tới khi mọi module chuyển sang /portal (docs/plans/restructure-execution.md giai đoạn 4).
LEGACY_PORTAL_PREFIXES = ("/admin", "/api/v1/inventory/staff")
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
    {"name": "shipping", "description": "API nội bộ cho trang giả lập vận chuyển."},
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
    portal_path_prefixes=LEGACY_PORTAL_PREFIXES,
)
app_dir = Path(__file__).parent
identity_dir = app_dir / "modules" / "identity"
# Mỗi module có thư mục templates/ được đăng ký dưới tiền tố trùng tên module.
for module_dir in sorted((app_dir / "modules").iterdir()):
    if (module_dir / "templates").is_dir():
        register_templates(module_dir.name, module_dir / "templates")
templates.env.globals.update(
    home_category_tiles=HOME_CATEGORY_TILES,
)

app.mount("/static/css", StaticFiles(directory=app_dir / "static" / "css"), name="static_css")
app.mount("/static/js", StaticFiles(directory=app_dir / "static" / "js"), name="static_js")
app.mount("/static/images", StaticFiles(directory=app_dir / "static" / "images"), name="static_images")
app.mount("/static/identity", StaticFiles(directory=identity_dir / "css"), name="identity_css")
app.mount("/static/shared", StaticFiles(directory=app_dir / "shared" / "static"), name="shared_static")
app.include_router(identity_router)
app.include_router(catalog_router)
app.include_router(inventory_router)
app.include_router(ordering_router)
app.include_router(shopping_router)
app.include_router(promotion_router)
app.include_router(shipping_router)
app.include_router(reporting_router)
app.include_router(search_router)
register_error_handlers(app)

