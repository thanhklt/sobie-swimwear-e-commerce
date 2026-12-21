"""Module shipping — giao tiếp webhook hai chiều với hệ thống vận chuyển GHTK (BR-006).

Use case: specs/use-cases/shipping/ (UC-36, UC-40).
Bảng sở hữu: không có bảng riêng.

Phạm vi:
- Gửi thông báo bàn giao (UC-40) và hủy vận đơn Chờ lấy hàng (UC-22) sang GHTK qua HTTP.
- Nhận webhook cập nhật trạng thái giao hàng từ GHTK tại POST /api/v1/webhooks/shipping (UC-36).

Phụ thuộc module khác (qua facade):
- ordering: đổi trạng thái đơn (kéo theo xuất hóa đơn hoặc cộng lại tồn).

Service công khai (qua facade):
- notify_order_handed_off, notify_order_cancelled
"""
