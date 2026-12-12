# Chi tiết đơn hàng nhân viên (URL cũ)

`GET /portal/ordering/orders/{order_code}`

Không còn trang chi tiết riêng hay popup. Chi tiết đơn hiển thị ở khung bên phải của danh sách (xem `staff-orders-list.md`). URL cũ chuyển hướng sang danh sách với đơn đó được chọn.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.staff_orders
    participant P as ordering.repository.orders
    participant DB as PostgreSQL
    NV->>R: GET /portal/ordering/orders/{code}
    R->>R: EMPLOYEE, mã đơn Crockford
    R->>S: staff_order_exists(code)
    S->>P: read_a_order_status_by_code
    P->>DB: SELECT order_status theo mã
    alt Không có đơn
        R-->>NV: 404 Không tìm thấy đơn hàng
    else Có đơn
        R-->>NV: 303 /portal/ordering/orders?selected={code} (giữ notice, error, cancel_error, cancelled)
    end
```
