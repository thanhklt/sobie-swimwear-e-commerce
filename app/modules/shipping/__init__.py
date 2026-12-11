"""Module shipping — API cho trang giả lập vận chuyển (BR-006).

Use case: specs/use-cases/shipping/ (UC-36).
Bảng sở hữu: không có bảng riêng.

Phạm vi:
- API cho ứng dụng shipping_mock chạy riêng, chỉ trả mã và trạng thái đơn.
- Nút cập nhật trạng thái giao hàng; giao thành công xuất hóa đơn, giao lỗi hoàn tồn.

Phụ thuộc module khác (qua facade):
- ordering: đổi trạng thái đơn (kéo theo xuất hóa đơn hoặc cộng lại tồn).

Service công khai:
- list_simulator_orders (lọc q / status), update_simulator_status
"""
