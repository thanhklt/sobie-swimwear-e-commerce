# Bàn giao vận chuyển từ chi tiết đơn

`POST /admin/orders/{order_code}/handoff` (`employee_handoff_order`)

Nút "Bàn giao vận chuyển" nằm ở đầu khung chi tiết của danh sách đơn (main–sub), form gửi `next` = URL danh sách đang xem. Trang `/admin/shipping` giữ nguyên và vẫn gọi `shipping_handoff_order` → cùng `ordering.service.handoff_order`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant P as ordering.staff_portal_service
    participant S as ordering.service
    participant Repo as ordering.repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/orders/{order_code}/handoff (+ next)
    R->>R: EMPLOYEE và Origin cùng nguồn
    R->>P: handoff_order(session_factory, code, account_key)
    P->>S: handoff_order(db, code, account_key)
    S->>Repo: UPDATE CONFIRMED sang AWAITING_PICKUP
    Repo->>DB: UPDATE có điều kiện + INSERT lịch sử EMPLOYEE
    alt Đơn đã xác nhận
        DB-->>R: commit
        R-->>NV: 303 danh sách, notice=handed_off
    else Không đúng trạng thái
        S-->>R: ValueError
        R-->>NV: 303 danh sách, error=handoff_failed
    else Không có đơn
        S-->>R: LookupError
        R-->>NV: 303 danh sách, error=not_found
    end
    Note over R,NV: Đích 303: /admin/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /admin/orders) + selected={code}
```
