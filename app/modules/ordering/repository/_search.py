"""Tiện ích tìm kiếm dùng chung cho repository/orders.py và repository/invoices.py.

Module riêng của thư mục repository (tiền tố `_`), không truy vấn DB.
"""

from sqlalchemy import func, literal

# Bỏ dấu tiếng Việt (UC-23 AC-16); không dùng extension unaccent để chạy được trên volume cũ.
_VI_ACCENTS = "áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ"
_VI_PLAIN = "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"


def _fold_col(column):
    return func.translate(func.lower(column), literal(_VI_ACCENTS), literal(_VI_PLAIN))


def _fold_vi(value: str) -> str:
    """Chuẩn hóa tìm kiếm: lower + bỏ dấu (Thùy và Thuỳ cùng thành thuy)."""
    return value.casefold().translate(str.maketrans(_VI_ACCENTS, _VI_PLAIN))


def _ilike_pattern(raw: str | None) -> str | None:
    """Trim, bỏ # ở đầu, bỏ dấu tiếng Việt, partial match. Giới hạn 100 ký tự [GD]."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    keyword = keyword[:100]
    if not keyword:
        return None
    folded = _fold_vi(keyword)
    escaped = folded.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _phone_digits_pattern(raw: str | None) -> str | None:
    """Khi từ khóa chủ yếu là số điện thoại: bỏ khoảng trắng/gạch để khớp SĐT lưu dạng liền."""
    keyword = (raw or "").strip()
    if keyword.startswith("#"):
        keyword = keyword.lstrip("#").strip()
    digits = "".join(ch for ch in keyword if ch.isdigit())
    if len(digits) < 3:
        return None
    non_digit = "".join(ch for ch in keyword if not ch.isdigit() and not ch.isspace() and ch not in "-.()/+")
    if non_digit:
        return None
    digits = digits[:100]
    escaped = digits.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
