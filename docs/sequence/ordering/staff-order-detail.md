# Chi tiết đơn hàng nhân viên

`GET /admin/orders/{order_code}`

- Trang đầy đủ: HTML `detail.html` (giữ cho redirect xác nhận/hủy/bàn giao/hóa đơn).
- Modal trên danh sách: `?modal=1` → partial `_order_detail_modal.html` (không đổi URL danh sách). Nếu phiên hết hạn, JS thấy `response.redirected` và chuyển cả trang sang trang đăng nhập.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant S as ordering.staff_portal_service
    participant P as ordering.repository
    participant I as identity.facade
    participant C as catalog.facade
    participant DB as PostgreSQL
    NV->>R: GET /admin/orders/{code} (?modal=1 tùy chọn)
    R->>R: EMPLOYEE, mã đơn Crockford
    R->>S: get_staff_order(code)
    S->>P: get_order_by_code
    P->>DB: SELECT đơn + phương thức
    alt Không có đơn
        S-->>R: None
        alt modal=1
            R-->>NV: 404 partial modal lỗi
        else trang đầy đủ
            R-->>NV: 404 Không tìm thấy đơn hàng
        end
    else Có đơn
        S->>P: Dòng hàng (kèm order_detail_net_amount) và lịch sử trạng thái
        S->>C: invoice_variant_details (tên, size, product_id, ảnh)
        S->>I: account_email
        S->>S: Giá dòng từ net_amount đã lưu, không đọc % khuyến mãi hiện tại
        Note over S: Thành tiền = net_amount; đơn giá = net // số lượng; tạm tính = giá gốc; mức giảm = tạm tính − (tổng − ship)
        S-->>R: Cờ xác nhận, hủy, bàn giao, xem hóa đơn; dòng có image_url
        alt modal=1
            R-->>NV: HTML modal chi tiết (giữ trang danh sách)
        else trang đầy đủ
            R-->>NV: HTML chi tiết + notice/error từ query
        end
    end
```
