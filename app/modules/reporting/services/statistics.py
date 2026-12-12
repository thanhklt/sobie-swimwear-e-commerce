from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.modules.catalog import facade as catalog
from app.modules.identity import facade as identity
from app.modules.ordering import facade as ordering_facade
from app.modules.reporting.schemas import (
    REPORTING_TIME_ZONE,
    AnnualFinancialSummary,
    PeriodChartGroup,
    PeriodColumn,
    PeriodRevenueRow,
    PeriodStatistics,
    QuarterTopEntry,
    QuarterlyStatistics,
    QuarterlyTopProduct,
    ReportPeriod,
)

STATISTICS_BESTSELLERS_LIMIT = 10
STATISTICS_QUARTER_TOP_LIMIT = 5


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
            await ordering_facade.get_variant_revenues(db, starts_at, ends_before)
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
            sales = await ordering_facade.get_sales_stats(db, starts_at, ends_before)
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
