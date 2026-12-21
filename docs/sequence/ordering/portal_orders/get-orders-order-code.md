# Chi tiết đơn hàng nhân viên (URL cũ)

`GET /portal/ordering/orders/{order_code}`

Không còn trang chi tiết riêng hay popup. Chi tiết đơn hiển thị ở khung bên phải của danh sách (xem `docs/sequence/ordering/portal_orders/get-orders.md`). URL cũ chuyển hướng sang danh sách với đơn đó được chọn.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant DB as PostgreSQL

    Browser->>Router: employee_order_detail() — GET /portal/ordering/orders/{order_code}
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403. OrderCodeParams sai trả trang 404 (register_validation_page)
    Router->>Service: staff_order_exists(session_factory, code)
    Note over Service,DB: session_factory() không mở transaction
    Service->>Repo: read_a_order_status_by_code(db, code)
    Repo->>DB: read_a_order_status_by_code() — SELECT order_status WHERE order_code
    DB-->>Repo: status | None
    Repo-->>Service: str | None
    Service-->>Router: bool
    alt Không có đơn
        Router-->>Browser: 404 render_not_found_page "Không tìm thấy đơn hàng"
    else Có đơn
        Router-->>Browser: 303 → /portal/ordering/orders?selected={code} kèm flash.flash_items()
    end
```
