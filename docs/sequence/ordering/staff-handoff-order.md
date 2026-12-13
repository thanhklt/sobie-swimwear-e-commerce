# Bàn giao vận chuyển từ chi tiết đơn

`POST /portal/ordering/orders/{order_code}/handoff` (`employee_handoff_order`)

Nút "Bàn giao vận chuyển" nằm ở đầu khung chi tiết của danh sách đơn (main–sub), form gửi `next` = URL danh sách đang xem.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant SF as shipping.facade
    participant GHTK as Shipping Simulator (GHTK :8001)
    participant DB as PostgreSQL
    NV->>R: POST /portal/ordering/orders/{order_code}/handoff (+ next)
    R->>R: EMPLOYEE và Origin cùng nguồn
    R->>S: handoff_order(session_factory, code, account_key)
    S->>Repo: update_a_order_to_awaiting_pickup: UPDATE CONFIRMED sang AWAITING_PICKUP
    Repo->>DB: UPDATE có điều kiện + INSERT lịch sử EMPLOYEE
    alt Đơn đã xác nhận
        S->>SF: notify_order_handed_off(code)
        SF->>GHTK: POST /api/shipments (Bearer token, order_code)
        alt GHTK nhận đơn thành công (201)
            DB-->>R: commit
            R-->>NV: 303 danh sách, notice=handed_off
        else Mất kết nối hoặc GHTK trả lỗi
            SF-->>S: ShippingCarrierError
            DB-->>S: rollback giữ nguyên CONFIRMED
            R-->>NV: 303 danh sách, error=carrier_unavailable
        end
    else Không đúng trạng thái
        S-->>R: ValueError
        R-->>NV: 303 danh sách, error=handoff_failed
    else Không có đơn
        S-->>R: LookupError
        R-->>NV: 303 danh sách, error=not_found
    end
    Note over R,NV: Đích 303: /portal/ordering/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /portal/ordering/orders) + selected={code}
```
