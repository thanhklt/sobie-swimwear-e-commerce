"""Standalone public shipping simulator entry point (default Docker port 8001)."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.modules.shipping.public_router import router as public_shipping_router

app = FastAPI(
    title="Sobie Shipping Simulator",
    description="Trang giả lập cập nhật trạng thái vận chuyển, chỉ hiển thị mã đơn và trạng thái.",
    version="v1",
)
app_dir = Path(__file__).parent
app.mount("/static/css", StaticFiles(directory=app_dir / "static" / "css"), name="static_css")
app.mount("/static/images", StaticFiles(directory=app_dir / "static" / "images"), name="static_images")
app.include_router(public_shipping_router)
