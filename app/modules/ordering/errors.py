"""Exception nghiệp vụ của module ordering.

Router bắt `errors.X`; service ném `errors.X`. Module khác chỉ thấy các exception được
facade xuất lại (ví dụ `ShippingStatusConflict`).
"""

ORDER_STATUS_LABELS = {
    "PENDING": "Chờ xác nhận",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Đã giao",
    "DELIVERY_FAILED": "Giao thất bại",
    "CANCELLED": "Đã hủy",
}

# Mã lỗi hủy đơn (CancellationError.code) → câu báo cho khách và Nhân viên (UC-22).
CUSTOMER_CANCELLATION_MESSAGES = {
    "forbidden": "Tài khoản của bạn không có quyền hủy đơn.",
    "failed": "Hủy đơn không thành công. Vui lòng thử lại.",
    **{
        f"status_{status.lower()}": f"Đơn đang ở trạng thái {label}. Không thể hủy đơn."
        for status, label in ORDER_STATUS_LABELS.items() if status != "PENDING"
    },
}


# UC-19, UC-20: đặt hàng.
class EmptyCartError(Exception):
    pass


class MissingShippingInfoError(Exception):
    pass


class InsufficientStockError(Exception):
    pass


class DiscountChangedError(Exception):
    pass


# UC-36: cập nhật trạng thái giao hàng (shipping bắt qua facade).
class ShippingStatusConflict(ValueError):
    def __init__(self, status: str):
        self.status = status
        self.status_label = ORDER_STATUS_LABELS[status]
        super().__init__(f"Đơn đang ở trạng thái {self.status_label}; không thể thực hiện thao tác này.")


# UC-22: hủy đơn.
class OrderNotFound(LookupError):
    pass


class CancellationError(ValueError):
    def __init__(self, message: str, *, code: str = "failed"):
        super().__init__(message)
        self.code = code


class CancellationReasonError(CancellationError):
    pass


# UC-27: hóa đơn.
class InvoiceUnavailableError(LookupError):
    """Đơn của khách chưa có hóa đơn được phép hiển thị."""
