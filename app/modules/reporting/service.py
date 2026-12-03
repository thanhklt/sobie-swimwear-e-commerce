"""Tổng hợp và đọc bảng xếp hạng bán chạy trong tuần."""

import logging
from datetime import UTC, datetime, timedelta

from pydantic import TypeAdapter, ValidationError
from redis.exceptions import RedisError

from app.modules.catalog import facade as catalog
from app.modules.ordering import facade as ordering
from app.redis.engine import get_redis

from .schemas import TopSeller

TOP_SELLERS_KEY = "reporting:top_sellers:week"
TOP_SELLERS_TTL = 1800
TOP_SELLERS_LIMIT = 15
_top_sellers_json = TypeAdapter(list[TopSeller])
logger = logging.getLogger(__name__)


async def compute_top_sellers(db, now: datetime, limit: int = TOP_SELLERS_LIMIT) -> list[TopSeller]:
    sales = await ordering.delivered_variant_sales(db, now - timedelta(hours=168))
    product_ids = await catalog.product_ids_for_variants(db, [row.variant_key for row in sales])
    totals: dict[str, tuple[int, datetime]] = {}
    for row in sales:
        product_id = product_ids.get(row.variant_key)
        if product_id is None:
            continue
        quantity, delivered_at = totals.get(product_id, (0, row.delivered_at))
        totals[product_id] = (quantity + row.quantity, max(delivered_at, row.delivered_at))

    ranked = sorted(totals)
    ranked.sort(key=totals.__getitem__, reverse=True)
    return [TopSeller(product_id=product_id, quantity=totals[product_id][0]) for product_id in ranked[:limit]]


# UC-09 Xem trang chủ / BR-002 — Làm mới top 15 bán chạy (specs/use-cases/catalog/UC-09-view-home-page.md)
async def refresh_top_sellers_cache(session_factory, redis) -> None:
    async with session_factory() as db:
        sellers = await compute_top_sellers(db, datetime.now(UTC))
    await redis.set(TOP_SELLERS_KEY, _top_sellers_json.dump_json(sellers), ex=TOP_SELLERS_TTL)


async def get_top_sellers(db) -> list[TopSeller]:
    try:
        cached = await get_redis().get(TOP_SELLERS_KEY)
        if cached:
            sellers = _top_sellers_json.validate_json(cached)
            if len(sellers) <= TOP_SELLERS_LIMIT and len({row.product_id for row in sellers}) == len(sellers):
                return sellers
            logger.warning("Invalid top sellers ranking in Redis")
        else:
            logger.warning("Top sellers cache miss")
    except (RedisError, OSError, RuntimeError, UnicodeError, ValidationError):
        logger.warning("Could not read top sellers from Redis", exc_info=True)

    return await compute_top_sellers(db, datetime.now(UTC))
