"""Trình bày số liệu Thống kê trong sổ làm việc Excel."""

from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.modules.reporting.schemas import REPORTING_TIME_ZONE, PeriodStatistics

_VND_NUMBER_FORMAT = '#,##0 "đ"'
_GROUP_META = {
    "product": ("Mã SP", "Sản phẩm", "sản phẩm"),
    "staff": ("Mã NV", "Nhân viên phụ trách", "nhân viên phụ trách"),
    "customer": ("Mã KH", "Khách hàng", "khách hàng"),
}
_LIMIT_TITLES = {
    "10": "Top 10",
    "20": "Top 20",
    "all": "Tất cả",
}
_SIDE_OUTER = Side(style="medium", color="B4C3BD")
_SIDE_INNER = Side(style="thin", color="CDD7D3")


def _build_section_titles(stats: PeriodStatistics) -> tuple[str, str]:
    _, _, noun = _GROUP_META[stats.group_by]
    limit_prefix = _LIMIT_TITLES[stats.limit_value]
    limit_title = f"{limit_prefix} {noun}"

    if stats.period_type == "month":
        end_month = stats.start_month + stats.month_count - 1
        banner = (
            f"Thống kê năm {stats.year} "
            f"({stats.month_count} tháng: T{stats.start_month} – T{end_month}) · Sobie Swimwear"
        )
        section_title = (
            f"{limit_title} theo tháng (T{stats.start_month} – T{end_month}/{stats.year})"
        )
        return banner, section_title

    if stats.period_type == "year":
        banner = f"Thống kê năm {stats.year} (theo năm hiện tại) · Sobie Swimwear"
        section_title = f"{limit_title} năm {stats.year}"
        return banner, section_title

    banner = f"Thống kê năm {stats.year} · Sobie Swimwear"
    section_title = f"{limit_title} theo doanh thu · Năm {stats.year}"
    return banner, section_title


def _apply_table_borders(
    sheet,
    *,
    start_row: int,
    end_row: int,
    end_col: int,
    header_row: int,
    footer_row: int | None = None,
    merged_footer_end_col: int = 1,
    subtotal_row: int | None = None,
) -> None:
    for row_idx in range(start_row, end_row + 1):
        is_merged_row = row_idx in (subtotal_row, footer_row)
        for col_idx in range(1, end_col + 1):
            in_merged = is_merged_row and col_idx <= merged_footer_end_col
            top = _SIDE_OUTER if row_idx in (start_row, footer_row) else _SIDE_INNER
            bottom = _SIDE_OUTER if row_idx in (header_row, end_row) else _SIDE_INNER

            if col_idx == 1:
                left = _SIDE_OUTER
            elif in_merged:
                left = None
            else:
                left = _SIDE_INNER

            if col_idx == end_col:
                right = _SIDE_OUTER
            elif in_merged and col_idx < merged_footer_end_col:
                right = None
            else:
                right = _SIDE_INNER

            sheet.cell(row_idx, col_idx).border = Border(
                left=left, right=right, top=top, bottom=bottom,
            )


def build_statistics_xlsx(stats: PeriodStatistics, exported_at: datetime) -> bytes:
    """Xuất bảng thu-chi 3 năm và bảng doanh thu theo kỳ đúng với bộ lọc hiện tại."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = f"Thống kê {stats.year}"

    code_label, name_label, _ = _GROUP_META[stats.group_by]
    is_yearly_mode = stats.period_type == "year"
    table2_headers = (
        ["Hạng", code_label, name_label, f"Doanh thu {stats.year}", "Tỷ trọng"]
        if is_yearly_mode
        else ["Hạng", code_label, name_label, *(col.label for col in stats.columns), "Tổng cộng"]
    )
    table2_cols = len(table2_headers)
    banner_cols = max(4, table2_cols)

    col_widths = [20, 18, 38]
    if is_yearly_mode:
        col_widths.extend([19, 14])
    else:
        col_widths.extend([19] * (table2_cols - 3))
    for index, width in enumerate(col_widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    heading_font = Font(bold=True)
    heading_fill = PatternFill(fill_type="solid", fgColor="EDF5F2")
    highlight_fill = PatternFill(fill_type="solid", fgColor="E8F3F1")
    align_left = Alignment(horizontal="left", vertical="center")
    align_center = Alignment(horizontal="center", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    def style_heading(row: int, last_column: int, *, right_from_col: int | None = None) -> None:
        for column in range(1, last_column + 1):
            cell = sheet.cell(row, column)
            cell.font = heading_font
            cell.fill = heading_fill
            if right_from_col is not None and column >= right_from_col:
                cell.alignment = align_right

    def format_amounts(row: int, first_column: int, last_column: int) -> None:
        for column in range(first_column, last_column + 1):
            cell = sheet.cell(row, column)
            cell.number_format = _VND_NUMBER_FORMAT
            cell.alignment = align_right

    banner_title, section2_title = _build_section_titles(stats)
    local_time = exported_at.astimezone(REPORTING_TIME_ZONE)
    sheet.append([banner_title])
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=banner_cols)
    style_heading(1, banner_cols)
    sheet.append([f"Xuất lúc {local_time:%d/%m/%Y %H:%M} (giờ Việt Nam)"])
    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=banner_cols)

    # Bảng 1: Thu, chi và lợi nhuận 3 năm gần nhất
    sheet.append(["Thu, chi và lợi nhuận (3 năm gần nhất)"])
    sheet.merge_cells("A3:D3")
    style_heading(3, 4)
    sheet.append(["Chỉ tiêu", *(item.year for item in stats.annual_summaries)])
    style_heading(4, 4, right_from_col=2)
    for label, attribute, is_highlight in (
        ("Tổng thu", "revenue", False),
        ("Tổng chi", "expense", False),
        ("Lợi nhuận ròng", "net_profit", True),
    ):
        sheet.append([label, *(getattr(item, attribute) for item in stats.annual_summaries)])
        row_idx = sheet.max_row
        sheet.cell(row_idx, 1).alignment = align_left
        format_amounts(row_idx, 2, 4)
        if is_highlight:
            for column in range(1, 5):
                cell = sheet.cell(row_idx, column)
                cell.font = heading_font
                cell.fill = highlight_fill
    _apply_table_borders(sheet, start_row=4, end_row=7, end_col=4, header_row=4)

    # Bảng 2: Doanh thu theo kỳ và tiêu chí lọc hiện tại
    sheet.append([])
    sheet.append([section2_title])
    section_row = sheet.max_row
    sheet.merge_cells(start_row=section_row, start_column=1, end_row=section_row, end_column=table2_cols)
    style_heading(section_row, table2_cols)

    if stats.rows:
        sheet.append(table2_headers)
        header_row = sheet.max_row
        style_heading(header_row, table2_cols, right_from_col=4)
        sheet.cell(header_row, 1).alignment = align_center
        sheet.cell(header_row, 2).alignment = align_left
        sheet.cell(header_row, 3).alignment = align_left

        for rank, item in enumerate(stats.rows, start=1):
            if is_yearly_mode:
                row_values = [rank, item.code, item.name, item.total, stats.share_text(item.share_percent)]
            else:
                row_values = [rank, item.code, item.name, *item.values, item.total]
            sheet.append(row_values)
            row_idx = sheet.max_row
            sheet.cell(row_idx, 1).alignment = align_center
            # Mã và tên đối tượng luôn là văn bản, kể cả khi bắt đầu bằng dấu bằng hoặc chữ số.
            sheet.cell(row_idx, 2).data_type = "s"
            sheet.cell(row_idx, 2).alignment = align_left
            sheet.cell(row_idx, 3).data_type = "s"
            sheet.cell(row_idx, 3).alignment = align_left
            if is_yearly_mode:
                format_amounts(row_idx, 4, 4)
                share_cell = sheet.cell(row_idx, 5)
                share_cell.data_type = "s"
                share_cell.alignment = align_right
            else:
                format_amounts(row_idx, 4, table2_cols)

        subtotal_row = None
        if is_yearly_mode:
            if stats.visible_total is not None:
                sheet.append([f"Tổng Top {stats.limit_value}", None, None,
                              stats.visible_total, stats.share_text(stats.visible_share)])
                subtotal_row = sheet.max_row
                sheet.merge_cells(start_row=subtotal_row, end_row=subtotal_row, start_column=1, end_column=3)
                format_amounts(subtotal_row, 4, 4)
                sheet.cell(subtotal_row, 5).alignment = align_right
            total_row_values = [f"Tổng doanh thu năm {stats.year}", None, None, stats.grand_total, stats.total_share_text]
        else:
            total_row_values = ["Tổng doanh thu trong kỳ", None, None, *stats.column_totals, stats.grand_total]
        sheet.append(total_row_values)
        total_row = sheet.max_row
        sheet.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=3)
        for column in range(1, table2_cols + 1):
            cell = sheet.cell(total_row, column)
            cell.font = heading_font
            cell.fill = highlight_fill
        sheet.cell(total_row, 1).alignment = align_left
        if is_yearly_mode:
            format_amounts(total_row, 4, 4)
            share_total_cell = sheet.cell(total_row, 5)
            share_total_cell.data_type = "s"
            share_total_cell.alignment = align_right
        else:
            format_amounts(total_row, 4, table2_cols)

        _apply_table_borders(
            sheet,
            start_row=header_row,
            end_row=total_row,
            end_col=table2_cols,
            header_row=header_row,
            footer_row=total_row,
            merged_footer_end_col=3,
            subtotal_row=subtotal_row,
        )
    else:
        sheet.append([f"Chưa có dữ liệu giao thành công trong năm {stats.year}."])
        empty_row = sheet.max_row
        sheet.merge_cells(start_row=empty_row, start_column=1, end_row=empty_row, end_column=table2_cols)
        sheet.cell(empty_row, 1).alignment = align_left
        _apply_table_borders(
            sheet,
            start_row=empty_row,
            end_row=empty_row,
            end_col=table2_cols,
            header_row=empty_row,
            footer_row=empty_row,
            merged_footer_end_col=table2_cols,
        )

    with BytesIO() as output:
        workbook.save(output)
        return output.getvalue()


_EXPORT_GROUP_SLUGS = {
    "product": "san-pham",
    "staff": "nhan-vien",
    "customer": "khach-hang",
}
_EXPORT_LIMIT_SLUGS = {
    "10": "top10",
    "20": "top20",
    "all": "tat-ca",
}


def statistics_export_filename(period_stats: PeriodStatistics) -> str:
    group_slug = _EXPORT_GROUP_SLUGS[period_stats.group_by]
    limit_slug = _EXPORT_LIMIT_SLUGS[period_stats.limit_value]
    if period_stats.period_type == "month":
        end_month = period_stats.start_month + period_stats.month_count - 1
        period_slug = f"T{period_stats.start_month}-T{end_month}"
    elif period_stats.period_type == "year":
        period_slug = "theo-nam"
    else:
        period_slug = "theo-quy"
    return f"thong-ke-{period_stats.year}-{group_slug}-{period_slug}-{limit_slug}.xlsx"
