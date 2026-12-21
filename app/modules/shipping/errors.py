"""Lỗi nghiệp vụ và kết nối đối tác vận chuyển của module shipping."""


class ShippingCarrierError(RuntimeError):
    """Không thể kết nối hoặc đồng bộ sự kiện đơn hàng tới hệ thống GHTK."""


from app.modules.ordering.facade import ShippingStatusConflict as ShippingStatusConflict  # noqa: E402
