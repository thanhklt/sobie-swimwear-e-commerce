"""Tác vụ làm mới cache bán chạy trong vòng đời ứng dụng."""

import asyncio
import logging

from .services import top_sellers

logger = logging.getLogger(__name__)


# UC-09 Xem trang chủ / BR-002 — Lịch làm mới bán chạy 10 phút (specs/use-cases/catalog/UC-09-view-home-page.md)
def start_top_sellers_job(session_factory, redis_factory) -> asyncio.Task[None]:
    async def run() -> None:
        while True:
            try:
                await top_sellers.refresh_top_sellers_cache(session_factory, redis_factory())
            except Exception:
                logger.exception("Could not refresh top sellers cache")
            await asyncio.sleep(600)

    return asyncio.create_task(run(), name="refresh-top-sellers")
