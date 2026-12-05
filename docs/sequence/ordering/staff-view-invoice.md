# Nhân viên xem hóa đơn

`GET /api/v1/ordering/staff/orders/{code}/invoice`

Mở từ chi tiết đơn hoặc danh sách hóa đơn (UC-27). Dữ liệu chỉ đọc từ snapshot UC-26 (kể cả trạng thái thanh toán và ảnh dòng hàng). Snapshot seed phẳng được chuẩn hóa trước khi render.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /orders/{code}/invoice
    R->>R: EMPLOYEE
    R->>S: get_staff_invoice(code)
    S->>P: get_invoice_by_order_code
    P->>DB: SELECT hóa đơn theo mã đơn, không lọc theo khách
    alt Có hóa đơn
        DB-->>S: Mã hóa đơn, thời điểm xuất, snapshot
        S->>S: Chuẩn hóa snapshot + line_total / payment_status / image_url
        S-->>R: Tiền nguyên VND, giờ Asia/Ho_Chi_Minh
        R-->>NV: HTML chỉ đọc Base Layout, không form sửa hoặc xóa
    else Đơn chưa có hóa đơn
        S->>P: order_status_by_code
        S-->>R: Đơn chưa có hóa đơn
        R-->>NV: 404, không đổi dữ liệu
    else Không có đơn
        S-->>R: Không tìm thấy đơn hàng
        R-->>NV: 404
    end
```
