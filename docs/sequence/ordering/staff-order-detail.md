# Chi tiết đơn hàng nhân viên

`GET /api/v1/ordering/staff/orders/{code}`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant I as identity.facade
    participant C as catalog.service
    participant DB as PostgreSQL
    NV->>R: GET /orders/{code}
    R->>R: EMPLOYEE, mã đơn Crockford
    R->>S: get_staff_order(code)
    S->>P: get_order_by_code
    P->>DB: SELECT đơn + phương thức
    alt Không có đơn
        S-->>R: None
        R-->>NV: 404 Không tìm thấy đơn hàng
    else Có đơn
        S->>P: Dòng hàng và lịch sử trạng thái
        S->>C: invoice_variant_details (tên, size, ảnh gallery đầu)
        S->>I: account_email
        S-->>R: Cờ xác nhận, hủy, bàn giao, xem hóa đơn; dòng có image_url
        R-->>NV: HTML chi tiết, thumb sản phẩm nếu có gallery
    end
```
