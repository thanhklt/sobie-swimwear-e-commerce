"""Cửa công khai của reporting cho các module khác."""

from .services import top_sellers
from .schemas import TopSeller


async def get_top_sellers(db) -> list[TopSeller]:
    return await top_sellers.get_top_sellers(db)
