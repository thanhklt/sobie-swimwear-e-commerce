# UC-36 — Danh sách đơn trên trang vận chuyển

```mermaid
sequenceDiagram
    actor Demo as Người demo
    participant Mock as Shipping Simulator
    participant R as shipping.routers.internal_shipping
    participant SS as shipping.services.simulator
    participant F as ordering.facade
    participant O as Ordering Service
    participant P as Ordering Repository
    participant DB as PostgreSQL
    Demo->>Mock: GET /?q=…&status=…
    Mock->>R: GET /api/v1/internal/shipping/orders (Bearer token)
    R->>R: Xác thực token
    R->>SS: list_simulator_orders(db)
    SS->>F: list_shipping_orders(db)
    F->>O: list_shipping_orders(db)
    O->>P: Đọc đơn AWAITING_PICKUP / SHIPPING / DELIVERY_FAILED
    P->>DB: SELECT mã đơn và trạng thái
    DB-->>SS: Mã và trạng thái qua Repository và Ordering
    Note over SS: Mã và trạng thái trống trả toàn bộ danh sách vận chuyển
    SS-->>R: Danh sách đã lọc
    R-->>Mock: JSON mã và trạng thái
    Mock-->>Demo: HTML hoặc JSON của trang giả lập
```
