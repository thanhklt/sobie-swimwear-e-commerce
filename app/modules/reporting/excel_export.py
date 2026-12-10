"""Trình bày số liệu Thống kê trong sổ làm việc Excel."""

from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.modules.reporting.schemas import REPORTING_TIME_ZONE, QuarterlyStatistics


def build_statistics_xlsx(stats: QuarterlyStatistics, exported_at: datetime) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = f"Thống kê {stats.year}"

    for index, width in enumerate((24, 15, 38, 17, 17, 17, 17, 17, 10), start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    heading_font = Font(bold=True)
    heading_fill = PatternFill(fill_type="solid", fgColor="EDF5F2")

    def style_heading(row: int, last_column: int) -> None:
        for column in range(1, last_column + 1):
            cell = sheet.cell(row, column)
            cell.font = heading_font
            cell.fill = heading_fill

    def format_amounts(row: int, first_column: int, last_column: int) -> None:
        for column in range(first_column, last_column + 1):
            sheet.cell(row, column).number_format = "#,##0"

    local_time = exported_at.astimezone(REPORTING_TIME_ZONE)
    sheet.append([f"Thống kê năm {stats.year} · Sobie Swimwear"])
    sheet.merge_cells("A1:I1")
    style_heading(1, 9)
    sheet.append([f"Xuất lúc {local_time:%d/%m/%Y %H:%M} (giờ Việt Nam)"])
    sheet.merge_cells("A2:I2")

    sheet.append(["Thu, chi và lợi nhuận (3 năm gần nhất)"])
    sheet.merge_cells("A3:E3")
    style_heading(3, 5)
    sheet.append(["Chỉ tiêu", *(item.year for item in stats.annual_summaries), "Đơn vị"])
    style_heading(4, 5)
    for label, attribute in (
        ("Tổng thu", "revenue"),
        ("Tổng chi", "expense"),
        ("Lợi nhuận ròng", "net_profit"),
    ):
        sheet.append([label, *(getattr(item, attribute) for item in stats.annual_summaries), "VNĐ"])
        format_amounts(sheet.max_row, 2, 4)

    sheet.append([])
    sheet.append([f"Top 10 sản phẩm theo doanh thu · Năm {stats.year}"])
    sheet.merge_cells("A9:I9")
    style_heading(9, 9)

    if stats.top_products:
        sheet.append(["Hạng", "Mã SP", "Sản phẩm", "Q1", "Q2", "Q3", "Q4", "Tổng cộng", "Đơn vị"])
        style_heading(10, 9)
        for rank, item in enumerate(stats.top_products, start=1):
            sheet.append([rank, item.code, item.name, *item.quarters, item.total, "VNĐ"])
            row = sheet.max_row
            # Mã và tên sản phẩm luôn là văn bản, kể cả khi bắt đầu bằng dấu bằng.
            sheet.cell(row, 2).data_type = "s"
            sheet.cell(row, 3).data_type = "s"
            format_amounts(row, 4, 8)

        sheet.append([
            "Tổng doanh thu trong kỳ", None, None,
            *stats.quarter_totals, sum(stats.quarter_totals), "VNĐ",
        ])
        total_row = sheet.max_row
        sheet.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=3)
        style_heading(total_row, 9)
        format_amounts(total_row, 4, 8)
    else:
        sheet.append([f"Chưa có sản phẩm giao thành công trong năm {stats.year}."])
        sheet.merge_cells("A10:I10")

    with BytesIO() as output:
        workbook.save(output)
        return output.getvalue()
