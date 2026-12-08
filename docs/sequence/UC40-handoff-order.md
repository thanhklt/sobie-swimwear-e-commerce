# UC-40 — Bàn giao đơn vận chuyển

## GET /admin/shipping

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Shipping
    participant S as Shipping Service
    participant F as ordering.facade
    participant O as Ordering Service
    participant P as Ordering Repository
    participant DB as PostgreSQL
    NV->>R: GET /admin/shipping?q=
    R->>R: Kiểm tra phiên và vai trò Nhân viên
    R->>S: list_orders_ready_for_handoff(db, q)
    S->>F: list_confirmed_orders(db)
    F->>O: Đọc các đơn sẵn sàng bàn giao
    O->>P: Lọc đơn đã xác nhận theo mã
    P->>DB: SELECT đơn CONFIRMED
    DB-->>R: Danh sách qua Repository và Service
    R-->>NV: HTML shipping/handoff.html trong portal chung, active_nav=shipping
```

## POST /admin/shipping/{code}/handoff

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Shipping
    participant S as Shipping Service
    participant F as ordering.facade
    participant O as Ordering Service
    participant P as Ordering Repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/shipping/{code}/handoff
    R->>R: Kiểm tra phiên Nhân viên và Origin
    R->>S: handoff_order(code, account_key)
    S->>F: handoff_order(code, account_key)
    F->>O: handoff_order(code, account_key)
    O->>P: Chuyển CONFIRMED thành AWAITING_PICKUP
    P->>DB: UPDATE có điều kiện + INSERT lịch sử trạng thái
    alt Đơn đã xác nhận
        DB-->>R: Commit
        R-->>NV: 303 về GET /admin/shipping
        Note over O,DB: Lần đọc danh sách UC-36 tiếp theo thấy đơn AWAITING_PICKUP.
    else Đơn chưa xác nhận hoặc không tồn tại
        O->>P: Đọc trạng thái hiện tại theo mã đơn
        P->>DB: SELECT order_status
        DB-->>R: Trạng thái hiện tại hoặc không tìm thấy
        R-->>NV: Hiện lỗi cụ thể; không đổi đơn
    end
```
