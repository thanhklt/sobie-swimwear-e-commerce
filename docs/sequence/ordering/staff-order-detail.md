# Chi tiết đơn hàng nhân viên (URL cũ)

`GET /admin/orders/{order_code}`

Không còn trang chi tiết riêng hay popup. Chi tiết đơn hiển thị ở khung bên phải của danh sách (xem `staff-orders-list.md`). URL cũ chuyển hướng sang danh sách với đơn đó được chọn.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant S as ordering.staff_portal_service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /admin/orders/{code}
    R->>R: EMPLOYEE, mã đơn Crockford
    R->>S: staff_order_exists(code)
    S->>P: order_status_by_code
    P->>DB: SELECT order_status theo mã
    alt Không có đơn
        R-->>NV: 404 Không tìm thấy đơn hàng
    else Có đơn
        R-->>NV: 303 /admin/orders?selected={code} (giữ notice, error, cancel_error, cancelled)
    end
```
