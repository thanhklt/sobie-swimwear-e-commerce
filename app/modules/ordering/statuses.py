"""Nhãn trạng thái đơn của module ordering: một nguồn cho mọi màn hình.

Module lá, chỉ chứa hằng. Nhãn theo `specs/entity-model/data_model_v2.dbml` (order.order_status)
và BR-GIAIDOAN1 (Trạng thái đơn). Module khác lấy qua `facade.order_status_labels()`.
"""

ORDER_STATUS_LABELS = {
    "PENDING": "Chưa xử lý",
    "CONFIRMED": "Đã xác nhận",
    "AWAITING_PICKUP": "Chờ lấy hàng",
    "SHIPPING": "Đang giao",
    "DELIVERED": "Giao thành công",
    "DELIVERY_FAILED": "Giao không thành công",
    "CANCELLED": "Đã hủy",
}

# UC-21 3d: bước cuối thanh tiến trình đơn của khách khi giao không thành công.
ORDER_PROGRESS_FAILED_LABEL = "Giao thất bại"
