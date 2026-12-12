"""Tổng hợp số liệu dashboard và bảng xếp hạng bán chạy cho trang chủ.

Module không có bảng riêng nên không có repository; mọi dữ liệu lấy qua service của module khác.
"""

import logging
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from pydantic import TypeAdapter, ValidationError
from redis.exceptions import RedisError

from app.modules.catalog import facade as catalog
from app.modules.identity import facade as identity
from app.modules.inventory import facade as inventory
from app.modules.ordering import facade as ordering_facade
from app.modules.ordering import service as ordering
from app.modules.reporting.schemas import (
    REPORTING_TIME_ZONE,
    AnnualFinancialSummary,
    Dashboard,
    PeriodChartGroup,
    PeriodColumn,
    PeriodRevenueRow,
    PeriodStatistics,
    QuarterTopEntry,
    QuarterlyStatistics,
    QuarterlyTopProduct,
    ReportPeriod,
    TopProduct,
    TopSeller,
)
from app.redis.engine import get_redis

DASHBOARD_BESTSELLERS_LIMIT = 10
STATISTICS_BESTSELLERS_LIMIT = 10
STATISTICS_QUARTER_TOP_LIMIT = 5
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


# UC-37 Xem dashboard — Main Flow 3, AC-1–AC-3, AC-5–AC-6 và AC-9 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_dashboard(period: ReportPeriod) -> Dashboard:
    from app.database.engine import session_factory

    starts_at, ends_before = period.utc_bounds()
    async with session_factory() as db:
        # AC-1, AC-2, AC-9 — Tính doanh thu và lợi nhuận theo ngày giao thành công.
        # Đếm đơn theo ngày tạo để thống kê trạng thái.
        sales = await ordering.get_sales_stats(db, starts_at, ends_before)
        # AC-5–AC-6 — Tiền nhập chỉ gồm phiếu đã xác nhận có ngày lập trong kỳ.
        purchase_totals = await inventory.get_purchase_totals(
            db, starts_at, ends_before
        )
        variants = await catalog.get_variants(db, set(sales.units_by_variant))

        # AC-3 — Cộng số lượng theo sản phẩm trước khi lấy Top 10.
        units_by_product: Counter[str] = Counter()
        product_names = {}
        for variant_key, quantity in sales.units_by_variant.items():
            variant = variants[variant_key]
            units_by_product[variant.product_code] += quantity
            product_names[variant.product_code] = variant.product_name

        ranked = sorted(units_by_product.items(), key=lambda row: (-row[1], row[0]))[
            :DASHBOARD_BESTSELLERS_LIMIT
        ]
        thumbnails = await catalog.get_product_thumbnails(db, {code for code, _ in ranked})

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
        purchase_totals=purchase_totals,
    )


def _period_buckets(
    year: int, period_type: str, month_count: int, start_month: int,
) -> tuple[tuple[PeriodColumn, ...], tuple[tuple[datetime, datetime], ...]]:
    if period_type == "month":
        month_specs = ReportPeriod.month_bounds(year, start_month, month_count)
        columns = tuple(PeriodColumn(f"M{month}", f"T{month}") for month, _, _ in month_specs)
        bounds = tuple((starts_at, ends_before) for _, starts_at, ends_before in month_specs)
        return columns, bounds
    if period_type == "year":
        return (PeriodColumn(str(year), f"Doanh thu {year}"),), (ReportPeriod.year_bounds(year),)
    columns = tuple(PeriodColumn(f"Q{index}", f"Quý {index}") for index in range(1, 5))
    return columns, ReportPeriod.quarter_bounds(year)


async def _collect_grouped_revenues(
    db, bucket_bounds: tuple[tuple[datetime, datetime], ...], group_by: str,
) -> tuple[dict[str, list[int]], dict[str, str]]:
    bucket_len = len(bucket_bounds)
    by_group: dict[str, list[int]] = {}
    group_names: dict[str, str] = {}

    if group_by == "product":
        bucket_revenues = [
            await ordering.get_variant_revenues(db, starts_at, ends_before)
            for starts_at, ends_before in bucket_bounds
        ]
        variant_keys = {
            variant_key
            for revenues in bucket_revenues
            for variant_key in revenues
        }
        if not variant_keys:
            return by_group, group_names
        variants = await catalog.get_variants(db, variant_keys)
        for bucket_index, revenues in enumerate(bucket_revenues):
            for variant_key, amount in revenues.items():
                variant = variants[variant_key]
                totals = by_group.setdefault(variant.product_code, [0] * bucket_len)
                totals[bucket_index] += amount
                group_names[variant.product_code] = variant.product_name
        return by_group, group_names

    fetcher = (
        ordering_facade.get_staff_revenues
        if group_by == "staff"
        else ordering_facade.get_customer_revenues
    )
    bucket_revenues = [
        await fetcher(db, starts_at, ends_before)
        for starts_at, ends_before in bucket_bounds
    ]
    account_keys = {
        account_key
        for revenues in bucket_revenues
        for account_key in revenues
        if account_key is not None
    }
    has_data = any(bool(revenues) for revenues in bucket_revenues)
    if not has_data:
        return by_group, group_names

    display_names = await identity.account_display_names(db, account_keys) if account_keys else {}
    for bucket_index, revenues in enumerate(bucket_revenues):
        for account_key, amount in revenues.items():
            if account_key is None:
                code = "UNASSIGNED"
                name = "Chưa phân công"
            else:
                code = str(account_key)
                name = display_names.get(account_key) or code
            totals = by_group.setdefault(code, [0] * bucket_len)
            totals[bucket_index] += amount
            group_names[code] = name
    return by_group, group_names


def _share_percent(amount: int, total: int) -> Decimal:
    if total <= 0 or amount <= 0:
        return Decimal("0.0")
    return (Decimal(amount) * Decimal("100") / Decimal(total)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP,
    )


async def get_statistics_data(
    year: int,
    *,
    reference_year: int | None = None,
    period_type: str = "quarter",
    group_by: str = "product",
    limit_value: str = "10",
    month_count: int = 3,
    start_month: int = 1,
) -> tuple[PeriodStatistics, QuarterlyStatistics]:
    """Thống kê thu-chi 3 năm gần nhất và doanh thu theo kỳ (quý / tháng / năm)."""
    from app.database.engine import session_factory

    base_year = (
        reference_year
        if reference_year is not None
        else datetime.now(REPORTING_TIME_ZONE).date().year
    )
    effective_year = base_year if period_type == "year" else year
    summary_years = [base_year - 2, base_year - 1, base_year]
    columns, bucket_bounds = _period_buckets(
        effective_year, period_type, month_count, start_month,
    )
    bucket_len = len(columns)
    row_limit = None if limit_value == "all" else int(limit_value)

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

        by_group, group_names = await _collect_grouped_revenues(
            db, bucket_bounds, group_by,
        )
        if not by_group:
            empty_totals = tuple(0 for _ in range(bucket_len))
            empty_groups = tuple(PeriodChartGroup(col.label, []) for col in columns)
            period_stats = PeriodStatistics(
                year=effective_year,
                period_type=period_type,
                group_by=group_by,
                limit_value=limit_value,
                month_count=month_count,
                start_month=start_month,
                annual_summaries=annual_summaries,
                columns=columns,
                rows=[],
                column_totals=empty_totals,
                grand_total=0,
                chart_groups=empty_groups,
                total_matching_count=0,
            )
            quarterly_stats = QuarterlyStatistics(
                year=effective_year,
                annual_summaries=annual_summaries,
                top_products=[],
                quarter_top_products=([], [], [], []),
                quarter_totals=(0, 0, 0, 0),
            )
            return period_stats, quarterly_stats

        chart_groups: list[PeriodChartGroup] = []
        for bucket_index, col in enumerate(columns):
            bucket_ranked = sorted(
                (
                    (code, totals[bucket_index])
                    for code, totals in by_group.items()
                    if totals[bucket_index] > 0
                ),
                key=lambda row: (-row[1], row[0]),
            )
            if period_type != "year":
                bucket_ranked = bucket_ranked[:STATISTICS_QUARTER_TOP_LIMIT]
            chart_groups.append(
                PeriodChartGroup(
                    label=col.label,
                    entries=[
                        QuarterTopEntry(code, group_names[code], amount)
                        for code, amount in bucket_ranked
                    ],
                )
            )

        sorted_groups = sorted(
            by_group.items(),
            key=lambda row: (-sum(row[1]), row[0]),
        )
        total_matching_count = len(sorted_groups)
        ranked = sorted_groups if row_limit is None else sorted_groups[:row_limit]

        thumbnails: dict[str, str] = {}
        if period_type == "quarter" and group_by == "product":
            thumbnails = await catalog.get_product_thumbnails(
                db, {code for code, _ in ranked[:STATISTICS_BESTSELLERS_LIMIT]}
            )

    # AC-18: giới hạn hiển thị chỉ áp dụng cho chi tiết của báo cáo năm.
    total_source = sorted_groups if period_type == "year" else ranked
    grand_total = sum(sum(totals) for _, totals in total_source)
    visible_total = None
    if period_type == "year" and len(ranked) < total_matching_count:
        visible_total = sum(sum(totals) for _, totals in ranked)
    rows = [
        PeriodRevenueRow(
            code=code,
            name=group_names[code],
            values=tuple(totals),
            total=sum(totals),
            share_percent=_share_percent(sum(totals), grand_total),
        )
        for code, totals in ranked
    ]
    column_totals = tuple(
        sum(totals[col_index] for _, totals in total_source)
        for col_index in range(bucket_len)
    )
    period_stats = PeriodStatistics(
        year=effective_year,
        period_type=period_type,
        group_by=group_by,
        limit_value=limit_value,
        month_count=month_count,
        start_month=start_month,
        annual_summaries=annual_summaries,
        columns=columns,
        rows=rows,
        column_totals=column_totals,
        grand_total=grand_total,
        chart_groups=tuple(chart_groups),
        total_matching_count=total_matching_count,
        visible_total=visible_total,
        visible_share=_share_percent(visible_total, grand_total) if visible_total is not None else None,
    )

    if period_type == "quarter" and group_by == "product":
        top_products = [
            QuarterlyTopProduct(
                code=code,
                name=group_names[code],
                quarters=(totals[0], totals[1], totals[2], totals[3]),
                total=sum(totals),
                image_url=thumbnails.get(code),
            )
            for code, totals in sorted_groups[:STATISTICS_BESTSELLERS_LIMIT]
        ]
        quarter_totals = (
            sum(item.quarters[0] for item in top_products),
            sum(item.quarters[1] for item in top_products),
            sum(item.quarters[2] for item in top_products),
            sum(item.quarters[3] for item in top_products),
        )
        quarterly_stats = QuarterlyStatistics(
            year=effective_year,
            annual_summaries=annual_summaries,
            top_products=top_products,
            quarter_top_products=tuple(group.entries for group in chart_groups),
            quarter_totals=quarter_totals,
        )
    else:
        quarterly_stats = QuarterlyStatistics(
            year=effective_year,
            annual_summaries=annual_summaries,
            top_products=[],
            quarter_top_products=([], [], [], []),
            quarter_totals=(0, 0, 0, 0),
        )
    return period_stats, quarterly_stats


# UC-37 Xem dashboard — Thống kê: AC-12–AC-15 (specs/use-cases/reporting/UC-37-view-dashboard.md)
async def get_quarterly_statistics(
    year: int, *, reference_year: int | None = None,
) -> QuarterlyStatistics:
    """Thống kê thu-chi 3 năm gần nhất, Top 10 sản phẩm năm và Top 5 từng quý."""
    _, quarterly_stats = await get_statistics_data(
        year, reference_year=reference_year, period_type="quarter", group_by="product", limit_value="10",
    )
    return quarterly_stats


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
