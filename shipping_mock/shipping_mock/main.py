"""Entry point for the standalone Shipping Simulator."""

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import AliasChoices, AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .router import router
from .sobie_client import SobieClient

_ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    sobie_base_url: AnyHttpUrl = "http://127.0.0.1:8000"
    # Dùng chung biến SHIPPING_MOCK_TOKEN với Sobie; vẫn nhận tên cũ SOBIE_SHIPPING_TOKEN.
    sobie_shipping_token: str = Field(
        default="",
        repr=False,
        validation_alias=AliasChoices("SHIPPING_MOCK_TOKEN", "SOBIE_SHIPPING_TOKEN"),
    )
    # Cổng của simulator; khác cổng 8000 của Sobie để chạy song song.
    shipping_mock_port: int = Field(default=8001, ge=1, le=65535)

    # Dùng chung file .env ở gốc repo với Sobie. "../.env" (tính từ thư mục chạy shipping_mock/)
    # dùng khi gói đã cài bằng pip vào môi trường riêng, lúc đó __file__ nằm trong site-packages.
    model_config = SettingsConfigDict(env_file=(_ROOT_ENV_FILE, "../.env"), extra="ignore")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    async with httpx.AsyncClient(
        base_url=str(settings.sobie_base_url),
        headers={"Authorization": f"Bearer {settings.sobie_shipping_token}"} if settings.sobie_shipping_token else {},
        timeout=5.0,
    ) as http:
        app.state.sobie_client = SobieClient(http)
        yield


app = FastAPI(title="Sobie Shipping Simulator", version="v1", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=Path(__file__).with_name("static")), name="static")
app.include_router(router)
