"""Cửa công khai của reporting cho các module khác."""

from . import service
from .schemas import TopSeller


async def get_top_sellers(db) -> list[TopSeller]:
    return await service.get_top_sellers(db)
