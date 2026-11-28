"""Điểm khởi tạo ứng dụng và đăng ký router của các module.

Module: identity, catalog, shopping, ordering, payment, promotion, inventory, shipping, reporting.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.error.handlers import register_error_handlers
from app.modules.reporting.router import router as reporting_router
from app.shared.web.session import SessionMiddleware

version = "v1"


class ProductImages(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


@asynccontextmanager
async def life_span(app: FastAPI):
    print("Server is starting")
    yield
    print("Shutdown the server")


app = FastAPI(
    title="sobie-swimwear-e-commerce",
    description="Trang web thương mại điện tử bán đồ bơi của sobie",
    version=version,
    lifespan=life_span,
)
app.add_middleware(SessionMiddleware)
register_error_handlers(app)
app.include_router(reporting_router)
app.mount(
    "/static/images/products",
    ProductImages(directory=Path(__file__).resolve().parent / "static" / "images" / "products"),
    name="product_images",
)


@app.get("/")
def root():
    return {"message": "Welcome to the Sobie Swimwear E-commerce API"}
