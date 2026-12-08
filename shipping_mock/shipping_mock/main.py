"""Entry point for the standalone Shipping Simulator."""

from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .router import router
from .sobie_client import SobieClient


class Settings(BaseSettings):
    sobie_base_url: AnyHttpUrl = "http://127.0.0.1:8000"
    sobie_shipping_token: str = Field(default="", repr=False)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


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
