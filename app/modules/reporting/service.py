"""Tổng hợp số liệu dashboard và bảng xếp hạng bán chạy cho trang chủ.

Module không có bảng riêng nên không có repository; mọi dữ liệu lấy qua service của module khác.
"""

import json
import logging
from collections import Counter
from collections.abc import Awaitable
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Protocol

from pydantic import TypeAdapter, ValidationError
from redis.exceptions import RedisError

from app.modules.catalog import facade as catalog
from app.modules.inventory import service as inventory
from app.modules.ordering import facade as ordering_facade
from app.modules.ordering import service as ordering
from app.modules.reporting.schemas import (
    REPORTING_TIME_ZONE,
    AnnualFinancialSummary,
    Dashboard,
    HomeBestseller,
    LowStock,
    QuarterlyStatistics,
    QuarterlyTopProduct,
    ReportPeriod,
    TopProduct,
    TopSeller,
)
from app.redis.engine import get_redis

DASHBOARD_BESTSELLERS_LIMIT = 10
STATISTICS_BESTSELLERS_LIMIT = 10
HOME_BESTSELLERS_CACHE_KEY = "reporting:home_bestsellers"
HOME_BESTSELLERS_TTL_SECONDS = 30 * 60
_HOME_BESTSELLERS_WINDOW = timedelta(hours=168)
_HOME_BESTSELLERS_LIMIT = 15
TOP_SELLERS_KEY = "reporting:top_sellers:week"
TOP_SELLERS_TTL = 1800
TOP_SELLERS_LIMIT = 15
_top_sellers_json = TypeAdapter(list[TopSeller])
logger = logging.getLogger(__name__)

ORDER_STATUS_LABELS = {
    "PENDING": "Chưa xử lý",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Giao thành công",
    "DELIVERY_FAILED": "Giao không thành công",
    "CANCELLED": "Đã hủy",
}


class BestsellerCacheWriter(Protocol):
    def set(self, name: str, value: str, *, ex: int) -> Awaitable[object]: ...


# UC-37 Xem dashboard — Main Flow 3.1–3.6, AC-1–AC-6 và AC-9
# specs/use-cases/reporting/UC-37-view-dashboard.md
async def get_dashboard(period: ReportPeriod) -> Dashboard:
    from app.database.engine import session_factory

    starts_at, ends_before = period.utc_bounds()
    async with session_factory() as db:
        # AC-1, AC-2, AC-9 — Tính doanh thu và lợi nhuận theo ngày giao thành công.
        # Đếm đơn theo ngày tạo để thống kê trạng thái.
        sales = await ordering.get_sales_stats(db, starts_at, ends_before)
        # AC-4–AC-6 — Luôn lấy tồn kho hiện tại, kể cả khi kỳ báo cáo trống.
        # Tiền nhập chỉ gồm phiếu đã xác nhận có ngày lập nằm trong kỳ.
        low_stock = await inventory.get_low_stock(db)
        purchase_totals = await inventory.get_purchase_totals(
            db, starts_at, ends_before
        )
        variants = await catalog.get_variants(
            db, set(sales.units_by_variant) | low_stock.keys()
        )

        # AC-3 — Cộng số lượng theo sản phẩm trước khi lấy Top 3.
        units_by_product: Counter[str] = Counter()
        product_names = {}
        for variant_key, quantity in sales.units_by_variant.items():
            variant = variants[variant_key]
            units_by_product[variant.product_code] += quantity
            product_names[variant.product_code] = variant.product_name

        ranked = sorted(units_by_product.items(), key=lambda row: (-row[1], row[0]))[
            :DASHBOARD_BESTSELLERS_LIMIT
        ]
        stock_variants = [(variants[key], quantity) for key, quantity in low_stock.items()]
        product_codes = {code for code, _ in ranked}
        product_codes.update(variant.product_code for variant, _ in stock_variants)
        thumbnails = await catalog.get_product_thumbnails(db, product_codes)

    return Dashboard(
        revenue=sales.revenue,
        gross_profit=sales.revenue - sales.cost_of_goods,
        orders_by_status={
            status: sales.orders_by_status.get(status, 0)
            for status in ORDER_STATUS_LABELS
        },
        top_products=[
            TopProduct(code, product_names[code], quantity, thumbnails.get(code))
            for code, quantity in ranked
        ],
        low_stock=sorted(
            (
                LowStock(
                    variant.sku,
                    variant.product_name,
                    quantity,
                    thumbnails.get(variant.product_code),
                )
                for variant, quantity in stock_variants
            ),
            key=lambda item: (item.quantity, item.sku),
        ),
        purchase_totals=purchase_totals,
    )


async def get_quarterly_statistics(
    year: int, *, reference_year: int | None = None,
) -> QuarterlyStatistics:
    """Thống kê thu-chi 3 năm gần nhất và Top 10 sản phẩm theo doanh thu 4 quý."""
    from app.database.engine import session_factory

    base_year = reference_year if reference_year is not None else datetime.now(REPORTING_TIME_ZONE).date().year
    summary_years = [base_year - 2, base_year - 1, base_year]

    async with session_factory() as db:
        annual_summaries: list[AnnualFinancialSummary] = []
        for summary_year in summary_years:
            starts_at, ends_before = ReportPeriod.year_bounds(summary_year)
            sales = await ordering.get_sales_stats(db, starts_at, ends_before)
            # [GD] Tổng chi tạm lấy theo giá vốn hàng bán của đơn giao thành công trong năm.
            annual_summaries.append(
                AnnualFinancialSummary(
                    year=summary_year,
                    revenue=sales.revenue,
                    expense=sales.cost_of_goods,
                    net_profit=sales.revenue - sales.cost_of_goods,
                )
            )

        quarter_revenues = [
            await ordering.get_variant_revenues(db, starts_at, ends_before)
            for starts_at, ends_before in ReportPeriod.quarter_bounds(year)
        ]
        variant_keys = {
            variant_key
            for revenues in quarter_revenues
            for variant_key in revenues
        }
        if not variant_keys:
            return QuarterlyStatistics(
                year=year,
                annual_summaries=annual_summaries,
                top_products=[],
                quarter_totals=(0, 0, 0, 0),
            )

        variants = await catalog.get_variants(db, variant_keys)
        by_product: dict[str, list[int]] = {}
        product_names: dict[str, str] = {}
        for quarter_index, revenues in enumerate(quarter_revenues):
            for variant_key, amount in revenues.items():
                variant = variants[variant_key]
                totals = by_product.setdefault(variant.product_code, [0, 0, 0, 0])
                totals[quarter_index] += amount
                product_names[variant.product_code] = variant.product_name

        ranked = sorted(
            by_product.items(),
            key=lambda row: (-sum(row[1]), row[0]),
        )[:STATISTICS_BESTSELLERS_LIMIT]
        thumbnails = await catalog.get_product_thumbnails(
            db, {code for code, _ in ranked}
        )

    top_products = [
        QuarterlyTopProduct(
            code=code,
            name=product_names[code],
            quarters=(totals[0], totals[1], totals[2], totals[3]),
            total=sum(totals),
            image_url=thumbnails.get(code),
        )
        for code, totals in ranked
    ]
    quarter_totals = (
        sum(item.quarters[0] for item in top_products),
        sum(item.quarters[1] for item in top_products),
        sum(item.quarters[2] for item in top_products),
        sum(item.quarters[3] for item in top_products),
    )
    return QuarterlyStatistics(
        year=year,
        annual_summaries=annual_summaries,
        top_products=top_products,
        quarter_totals=quarter_totals,
    )


# UC-09 Xem trang chủ — AC-8, AC-9, AC-12, AC-13, AC-19 và AC-25
# specs/use-cases/catalog/UC-09-view-home-page.md
async def get_home_bestsellers(*, now: datetime | None = None) -> list[HomeBestseller]:
    """Tính Top 15 từ dữ liệu đơn hiện tại để catalog dùng khi cần fallback."""
    from app.database.engine import session_factory

    if now is not None and now.utcoffset() is None:
        raise ValueError("Mốc tính bảng xếp hạng phải có múi giờ.")
    ends_at = now.astimezone(UTC) if now is not None else datetime.now(UTC)
    starts_at = ends_at - _HOME_BESTSELLERS_WINDOW

    async with session_factory() as db:
        variant_sales = await ordering.get_units_sold(db, starts_at, ends_at)
        variants = await catalog.get_variants(db, set(variant_sales))

    units_by_product: Counter[str] = Counter()
    latest_order_by_product: dict[str, datetime] = {}
    for variant_key, sale in variant_sales.items():
        product_id = variants[variant_key].product_code
        units_by_product[product_id] += sale.quantity
        latest_order_by_product[product_id] = max(
            latest_order_by_product.get(product_id, sale.latest_order_at),
            sale.latest_order_at,
        )

    # AC-13 — Khoảng cách ngắn hơn tới ends_at tương ứng với đơn đặt gần hơn.
    ranked = sorted(
        units_by_product,
        key=lambda product_id: (
            -units_by_product[product_id],
            ends_at - latest_order_by_product[product_id],
            product_id,
        ),
    )[:_HOME_BESTSELLERS_LIMIT]
    return [
        HomeBestseller(product_id, units_by_product[product_id])
        for product_id in ranked
    ]


# UC-09 Xem trang chủ — AC-6, AC-8 và AC-25
# specs/use-cases/catalog/UC-09-view-home-page.md
async def refresh_bestsellers(
    redis: BestsellerCacheWriter, *, now: datetime | None = None
) -> None:
    """Tính lại bảng xếp hạng và ghi Top 15 vào Redis trong 30 phút."""
    top = await get_home_bestsellers(now=now)
    payload = json.dumps([asdict(product) for product in top])
    await redis.set(
        HOME_BESTSELLERS_CACHE_KEY, payload, ex=HOME_BESTSELLERS_TTL_SECONDS
    )


async def compute_top_sellers(db, now: datetime, limit: int = TOP_SELLERS_LIMIT) -> list[TopSeller]:
    sales = await ordering_facade.delivered_variant_sales(db, now - timedelta(hours=168))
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
