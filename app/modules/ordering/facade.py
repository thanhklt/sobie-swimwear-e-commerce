"""Cửa công khai của ordering cho các module khác."""

from datetime import datetime

from . import service


async def delivered_variant_sales(db, since: datetime):
    return await service.delivered_variant_sales(db, since)
