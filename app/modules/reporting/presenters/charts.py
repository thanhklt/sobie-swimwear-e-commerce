import math
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from app.modules.reporting.schemas import (
    GROUP_BY_OPTIONS,
    LIMIT_OPTIONS,
    MONTH_COUNT_OPTIONS,
    PERIOD_TYPE_OPTIONS,
    PeriodStatistics,
)
from app.shared import formatting

QUARTER_RANK_COLORS = ("#3B608C", "#007F7B", "#7657AD", "#A85F2D", "#A23D69")
PIE_COLORS = ("#285783", "#007d76", "#7653ae", "#ad5223", "#a53360", "#647e8b")
_GROUP_BY_NOUNS = {
    "product": "sản phẩm",
    "staff": "nhân viên phụ trách",
    "customer": "khách hàng",
}
_SECTION_TITLES = {
    "product": "Doanh thu sản phẩm theo kỳ",
    "staff": "Doanh thu theo nhân viên phụ trách",
    "customer": "Doanh thu theo khách hàng",
}


def _format_millions(amount: int) -> str:
    millions = Decimal(abs(amount)) / Decimal("1000000")
    sign = "-" if amount < 0 else ""
    if millions == 0:
        return "0"
    if abs(millions) >= Decimal("100"):
        rounded = millions.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return sign + f"{int(rounded):,}".replace(",", ".")
    step = Decimal("0.1") if abs(millions) >= Decimal("0.1") else Decimal("0.01")
    rounded = millions.quantize(step, rounding=ROUND_HALF_UP)
    if rounded == 0:
        return "0"
    text = f"{rounded:f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if "." in text:
        whole, frac = text.split(".", 1)
        return sign + f"{int(whole):,}".replace(",", ".") + "," + frac
    return sign + f"{int(text):,}".replace(",", ".")


def _format_vnd(amount: int) -> str:
    return formatting.vnd_report(amount)


def _format_amount(amount: int) -> str:
    return formatting.group_thousands(amount)


_AXIS_NICE_FACTORS = (
    Decimal("1"),
    Decimal("1.5"),
    Decimal("2"),
    Decimal("2.5"),
    Decimal("3"),
    Decimal("4"),
    Decimal("5"),
    Decimal("6"),
    Decimal("7.5"),
    Decimal("8"),
    Decimal("10"),
)


def _nice_axis_max(raw_max: int, *, steps: int = 5) -> int:
    if raw_max <= 0:
        return steps * 1_000_000
    magnitude = 10 ** (len(str(raw_max)) - 1)
    for factor in _AXIS_NICE_FACTORS:
        candidate = int((factor * magnitude).to_integral_value(rounding=ROUND_CEILING))
        if candidate >= raw_max and candidate >= steps:
            return candidate
    return max(steps, 10 * magnitude)


def _bar_height_percent(amount: int, axis_max: int) -> str:
    if amount <= 0 or axis_max <= 0:
        return "0"
    pct = (Decimal(amount) * Decimal("100") / Decimal(axis_max)).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP,
    )
    return str(min(Decimal("100"), pct))


def _build_pie_chart(rows: list, *, grand_total: int, group_by: str) -> dict:
    if grand_total <= 0 or not rows:
        return {"empty": True, "slices": [], "subtitle": ""}

    noun = _GROUP_BY_NOUNS[group_by]
    raw_slices = [(row.name, row.amount) for row in rows[:5]]
    if len(rows) > 5:
        rest_total = grand_total - sum(amount for _, amount in raw_slices)
        if rest_total > 0:
            raw_slices.append((f"{len(rows) - 5} {noun} còn lại", rest_total))

    cx, cy, outer_r, inner_r = 110.0, 110.0, 96.0, 48.0
    angle = -math.pi / 2
    slices = []
    positive_slices = [(name, amount) for name, amount in raw_slices if amount > 0]
    for index, (name, amount) in enumerate(positive_slices):
        share = (Decimal(amount) * Decimal("100") / Decimal(grand_total)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP,
        )
        color = PIE_COLORS[index % len(PIE_COLORS)]
        sweep = (amount / grand_total) * 2 * math.pi
        is_full = len(positive_slices) == 1
        if is_full:
            # SVG arc với điểm đầu trùng điểm cuối sẽ bị ẩn nên tách thành hai nửa vòng tròn.
            path_d = (
                f"M {cx:.2f} {cy - outer_r:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 1 1 {cx:.2f} {cy + outer_r:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 1 1 {cx:.2f} {cy - outer_r:.2f} Z "
                f"M {cx:.2f} {cy - inner_r:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 1 0 {cx:.2f} {cy + inner_r:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 1 0 {cx:.2f} {cy - inner_r:.2f} Z"
            )
            label_x, label_y = cx, cy - (outer_r + inner_r) / 2
        else:
            x1 = cx + outer_r * math.cos(angle)
            y1 = cy + outer_r * math.sin(angle)
            x2 = cx + outer_r * math.cos(angle + sweep)
            y2 = cy + outer_r * math.sin(angle + sweep)
            ix1 = cx + inner_r * math.cos(angle + sweep)
            iy1 = cy + inner_r * math.sin(angle + sweep)
            ix2 = cx + inner_r * math.cos(angle)
            iy2 = cy + inner_r * math.sin(angle)
            large = 1 if sweep > math.pi else 0
            path_d = (
                f"M {x1:.2f} {y1:.2f} "
                f"A {outer_r:.2f} {outer_r:.2f} 0 {large} 1 {x2:.2f} {y2:.2f} "
                f"L {ix1:.2f} {iy1:.2f} "
                f"A {inner_r:.2f} {inner_r:.2f} 0 {large} 0 {ix2:.2f} {iy2:.2f} Z"
            )
            mid = angle + sweep / 2
            label_r = (outer_r + inner_r) / 2
            label_x = cx + label_r * math.cos(mid)
            label_y = cy + label_r * math.sin(mid)
            angle += sweep

        pct_text = f"{share}%"
        slices.append({
            "name": name,
            "vnd": _format_vnd(amount),
            "pct": pct_text,
            "show_pct_label": share >= Decimal("6.0"),
            "label_x": f"{label_x:.1f}",
            "label_y": f"{label_y:.1f}",
            "color": color,
            "path_d": path_d,
            "tip_title": f"{name}",
            "tip_value": f"{_format_vnd(amount)} ({pct_text})",
        })

    return {
        "empty": False,
        "slices": slices,
        "subtitle": (
            f"Top 5 và {len(rows) - 5} {noun} còn lại" if len(rows) > 5 else f"{len(rows)} {noun}"
        ),
    }


def statistics_context(period_stats: PeriodStatistics, current_year: int) -> dict:
    year_options = sorted(
        {period_stats.year, current_year, *range(max(1900, current_year - 4), current_year + 1)},
        reverse=True,
    )

    largest = max(
        (max(row.revenue, row.expense, abs(row.net_profit)) for row in period_stats.annual_summaries),
        default=0,
    )
    annual_steps = 5
    annual_axis_max = _nice_axis_max(largest, steps=annual_steps)
    step = annual_axis_max // annual_steps
    smallest_profit = min((row.net_profit for row in period_stats.annual_summaries), default=0)
    negative_steps = (max(0, -smallest_profit) + step - 1) // step
    below_zero = negative_steps * step
    annual_axis_span = annual_axis_max + below_zero
    annual_ticks = tuple(_format_millions(tick * step) for tick in range(annual_steps, -negative_steps - 1, -1))
    annual_zero_pct = _bar_height_percent(below_zero, annual_axis_span)
    annual_bars = [
        {
            "year": row.year,
            "series": [
                {
                    "label": label,
                    "color": color,
                    "pct": _bar_height_percent(abs(amount), annual_axis_span),
                    "negative": amount < 0,
                    "vnd": _format_vnd(amount),
                }
                for label, color, amount in (
                    ("Tổng thu", "var(--teal)", row.revenue),
                    ("Tổng chi", "var(--slate-bar)", row.expense),
                    ("Lợi nhuận ròng", "#b5df3b", row.net_profit),
                )
            ],
        }
        for row in period_stats.annual_summaries
    ]

    product_rows = [
        {
            "rank": index,
            "code": row.code,
            "name": row.name,
            "cells": [
                {
                    "text": _format_amount(val),
                    "title": _format_vnd(val),
                }
                for val in row.values
            ],
            "quarters": [
                {
                    "text": _format_amount(val),
                    "title": _format_vnd(val),
                }
                for val in row.values
            ],
            "total_text": _format_amount(row.total),
            "total_title": _format_vnd(row.total),
            "share_text": period_stats.share_text(row.share_percent),
        }
        for index, row in enumerate(period_stats.rows, start=1)
    ]

    largest_period_entry = max(
        (entry.amount for group in period_stats.chart_groups for entry in group.entries),
        default=0,
    )
    period_steps = 5
    quarter_axis_max = _nice_axis_max(largest_period_entry, steps=period_steps)
    quarter_ticks = tuple(
        _format_millions((quarter_axis_max * step) // period_steps)
        for step in range(period_steps, -1, -1)
    )
    quarter_groups = [
        {
            "label": group.label,
            "bars": [
                {
                    "rank": rank,
                    "name": entry.name,
                    "code": entry.code,
                    "pct": _bar_height_percent(entry.amount, quarter_axis_max),
                    "vnd": _format_vnd(entry.amount),
                    "color": QUARTER_RANK_COLORS[rank - 1],
                }
                for rank, entry in enumerate(group.entries[:5], start=1)
            ],
            "empty": not group.entries,
        }
        for group in period_stats.chart_groups
    ]
    pie_chart = (
        _build_pie_chart(
            period_stats.chart_groups[0].entries,
            grand_total=period_stats.grand_total,
            group_by=period_stats.group_by,
        )
        if period_stats.period_type == "year"
        else None
    )

    noun = _GROUP_BY_NOUNS[period_stats.group_by]
    limit_title = (
        f"Top {period_stats.limit_value} {noun}"
        if period_stats.limit_value != "all"
        else f"Tất cả {noun}"
    )
    if period_stats.period_type == "month":
        end_month = period_stats.start_month + period_stats.month_count - 1
        table_title = f"{limit_title} theo tháng (T{period_stats.start_month} – T{end_month}/{period_stats.year})"
        chart_title = f"Top 5 {noun} theo tháng"
        chart_subtitle = "Đơn vị: triệu đồng"
    elif period_stats.period_type == "year":
        table_title = f"{limit_title} năm {period_stats.year}"
        chart_title = f"Tỷ trọng doanh thu năm {period_stats.year}"
        chart_subtitle = pie_chart["subtitle"]
    else:
        table_title = f"{limit_title} theo doanh thu"
        chart_title = f"Top 5 {noun} theo quý"
        chart_subtitle = "Xếp theo doanh thu trong từng quý · Đơn vị: triệu đồng"

    start_month_options = list(range(1, 14 - period_stats.month_count))
    section_title = _SECTION_TITLES[period_stats.group_by]

    return {
        "year_options": year_options,
        "group_by_options": GROUP_BY_OPTIONS,
        "limit_options": LIMIT_OPTIONS,
        "period_type_options": PERIOD_TYPE_OPTIONS,
        "month_count_options": MONTH_COUNT_OPTIONS,
        "start_month_options": start_month_options,
        "group_by_label": dict(GROUP_BY_OPTIONS)[period_stats.group_by],
        "section_title": section_title,
        "table_title": table_title,
        "chart_title": chart_title,
        "chart_subtitle": chart_subtitle,
        "annual_ticks": annual_ticks,
        "annual_zero_pct": annual_zero_pct,
        "annual_bars": annual_bars,
        "product_rows": product_rows,
        "quarter_ticks": quarter_ticks,
        "quarter_groups": quarter_groups,
        "pie_chart": pie_chart,
        "format_millions": _format_millions,
        "format_vnd": _format_vnd,
        "format_amount": _format_amount,
        "active_nav": "statistics",
    }
