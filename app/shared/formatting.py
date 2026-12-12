"""Định dạng hiển thị dùng chung, không mang nghiệp vụ.

Tiền là số nguyên VND. Mỗi kiểu hiển thị đang dùng ở một nơi riêng, giữ đúng như giao diện hiện có.
"""

from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")
VN_WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")


def group_thousands(amount) -> str:
    """1000000 -> "1.000.000"."""
    return f"{int(amount):,}".replace(",", ".")


def vnd_storefront(amount) -> str:
    """Giá trên storefront: "1.000₫"."""
    return group_thousands(amount) + "₫"


def vnd_portal(amount) -> str:
    """Tiền trên portal nhân viên và hóa đơn: "1.000 đ"."""
    return group_thousands(amount) + " đ"


def vnd_plain(amount) -> str:
    """Tiền trong câu thông báo khuyến mãi: "1.000đ"."""
    return group_thousands(amount) + "đ"


def vnd_report(amount) -> str:
    """Tiền trên trang báo cáo: "1.000 ₫"."""
    return group_thousands(amount) + " ₫"


def vn_datetime(value: datetime) -> str:
    """Thời điểm UTC hiển thị theo giờ Việt Nam: "dd/mm/yyyy HH:MM"."""
    return value.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


def vn_weekday(value: datetime) -> str:
    return VN_WEEKDAYS[value.weekday()]


def vn_now() -> datetime:
    return datetime.now(VN_TZ)
