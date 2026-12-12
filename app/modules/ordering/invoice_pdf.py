"""Xuất PDF hóa đơn nhân viên (A4, tiếng Việt)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import MethodReturnValue, XPos, YPos

_FONT_DIR = Path(__file__).resolve().parents[2] / "static" / "fonts"
_FONT_REGULAR = _FONT_DIR / "DejaVuSans.ttf"
_FONT_BOLD = _FONT_DIR / "DejaVuSans-Bold.ttf"


def _vnd(amount: int) -> str:
    return f"{int(amount):,} đ".replace(",", ".")


def _discount_vnd(amount: int) -> str:
    value = abs(int(amount or 0))
    if value == 0:
        return _vnd(0)
    return f"−{_vnd(value)}"


class _InvoicePDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Invoice", size=8)
        self.set_text_color(90, 90, 90)
        self.cell(0, 8, f"Trang {self.page_no()}/{{nb}}", align="C")


def _draw_table_header(pdf: FPDF, widths: tuple[int, ...]) -> None:
    headers = ("Sản phẩm", "SL", "Đơn giá gốc", "Giảm giá", "Thành tiền")
    pdf.set_fill_color(236, 241, 238)
    pdf.set_font("Invoice", style="B", size=8)
    pdf.set_text_color(11, 32, 43)
    for title, width, align in zip(headers, widths, ("L", "C", "R", "R", "R")):
        pdf.cell(width, 7, title, fill=True, align=align)
    pdf.ln()
    pdf.set_font("Invoice", size=9)


# UC-27 Xem hóa đơn — Xuất PDF hóa đơn cho nhân viên (specs/use-cases/ordering/UC-27-view-invoice.md)
def build_invoice_pdf(invoice: dict) -> bytes:
    if not _FONT_REGULAR.is_file() or not _FONT_BOLD.is_file():
        raise RuntimeError("Thiếu font Unicode để xuất PDF hóa đơn.")

    pdf = _InvoicePDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_font("Invoice", fname=str(_FONT_REGULAR))
    pdf.add_font("Invoice", style="B", fname=str(_FONT_BOLD))
    pdf.add_page()

    pdf.set_font("Invoice", style="B", size=18)
    pdf.set_text_color(11, 32, 43)
    pdf.cell(0, 8, "SOBIE", ln=True)
    pdf.set_font("Invoice", size=10)
    pdf.set_text_color(92, 113, 120)
    pdf.cell(0, 5, "Swimwear", ln=True)
    pdf.ln(4)

    pdf.set_font("Invoice", style="B", size=14)
    pdf.set_text_color(11, 32, 43)
    pdf.cell(0, 7, "HÓA ĐƠN BÁN HÀNG", ln=True)
    pdf.set_font("Invoice", style="B", size=11)
    pdf.set_text_color(15, 118, 110)
    pdf.cell(0, 6, invoice["invoice_id"], ln=True)
    pdf.ln(3)

    info_rows = [
        ("Mã đơn", f"#{invoice['order_code']}"),
        ("Ngày xuất", invoice.get("issued_display") or invoice["issued_label"]),
        ("Khách hàng", invoice.get("customer_name") or "—"),
        ("Thanh toán", invoice.get("payment_label") or "—"),
        ("Người nhận", invoice.get("recipient_name") or invoice.get("customer_name") or "—"),
        ("Email", invoice.get("email") or "—"),
    ]
    pdf.set_font("Invoice", size=10)
    col_w = 95
    for index in range(0, len(info_rows), 2):
        left = info_rows[index]
        right = info_rows[index + 1] if index + 1 < len(info_rows) else None
        y = pdf.get_y()
        pdf.set_text_color(92, 113, 120)
        pdf.set_font("Invoice", size=8)
        pdf.set_xy(10, y)
        pdf.cell(col_w, 4, left[0], ln=0)
        if right:
            pdf.set_xy(10 + col_w, y)
            pdf.cell(col_w, 4, right[0], ln=0)
        pdf.set_text_color(11, 32, 43)
        pdf.set_font("Invoice", size=10)
        pdf.set_xy(10, y + 4)
        pdf.multi_cell(col_w - 4, 5, left[1], ln=0)
        left_h = pdf.get_y() - (y + 4)
        if right:
            pdf.set_xy(10 + col_w, y + 4)
            pdf.multi_cell(col_w - 4, 5, right[1], ln=0)
            right_h = pdf.get_y() - (y + 4)
            pdf.set_y(y + 4 + max(left_h, right_h) + 3)
        else:
            pdf.set_y(y + 4 + left_h + 3)

    pdf.ln(2)
    widths = (70, 14, 32, 32, 32)
    _draw_table_header(pdf, widths)
    for item in invoice.get("lines") or []:
        name = " ".join((item.get("name") or "").split())
        description = [name or "Sản phẩm"]
        if variant := " ".join((item.get("variant_label") or "").split()):
            description.append(variant)
        line_discount = int(item.get("line_discount") or 0)
        groups = item.get("unit_price_groups") or []
        discounted_price = item.get("discounted_unit_price")
        if len(groups) > 1:
            allocation = " + ".join(f"{group['quantity']} × {_vnd(group['unit_price'])}" for group in groups)
            description.append(f"Sau giảm: {allocation}")
        elif line_discount and discounted_price is not None:
            description.append(f"Sau giảm: {_vnd(discounted_price)}")
        name = "\n".join(description)
        name_height = pdf.multi_cell(widths[0], 5, name, dry_run=True, output=MethodReturnValue.HEIGHT)
        row_height = max(name_height, 8)
        if pdf.will_page_break(row_height):
            pdf.add_page()
            _draw_table_header(pdf, widths)
        start_x, start_y = pdf.get_x(), pdf.get_y()
        pdf.multi_cell(widths[0], 5, name, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_xy(start_x + widths[0], start_y)
        pdf.cell(widths[1], 5, str(item.get("quantity") or 0), align="C")
        pdf.cell(widths[2], 5, _vnd(item.get("unit_price") or 0), align="R")
        pdf.cell(widths[3], 5, _vnd(line_discount) if line_discount else "—", align="R")
        pdf.cell(widths[4], 5, _vnd(item.get("line_total") or 0), align="R")
        pdf.set_xy(start_x, start_y + row_height)

    pdf.ln(4)
    summary = [
        ("Tạm tính", _vnd(invoice.get("subtotal") or 0)),
        ("Giảm giá", _discount_vnd(invoice.get("discount_total") or 0)),
        ("Phí vận chuyển", _vnd(invoice.get("shipping_fee") or 0)),
    ]
    pdf.set_font("Invoice", size=10)
    for label, value in summary:
        pdf.cell(130, 6, label, align="L")
        pdf.cell(50, 6, value, align="R", ln=True)

    pdf.ln(1)
    pdf.set_fill_color(234, 243, 208)
    pdf.set_font("Invoice", style="B", size=11)
    pdf.cell(130, 9, "Tổng thanh toán", fill=True, align="L")
    pdf.cell(50, 9, _vnd(invoice.get("total") or 0), fill=True, align="R", ln=True)

    buffer = BytesIO()
    pdf.output(buffer)
    return buffer.getvalue()
