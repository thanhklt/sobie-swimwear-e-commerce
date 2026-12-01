# Danh sách đơn hàng nhân viên

`GET /api/v1/ordering/staff/orders`

UC-23 Main 1–12; 2a; AC-6, AC-9–AC-24. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /orders?status&payment_method&payment_status&preset&amount_preset&q&page
    R->>R: EMPLOYEE; validate StaffOrdersQuery
    Note over R: UI Thanh toán map sang payment_method + payment_status độc lập
    Note over R: preset/amount != custom bỏ qua date_*/amount_* sót
    alt Khoảng tùy chỉnh không hợp lệ
        R-->>NV: HTML form + lỗi; không lọc theo điều kiện lỗi
    else Hợp lệ
        R->>S: list_staff_orders(...)
        S->>S: Bounds HCM; future date; order_total_price
        S->>P: count_staff_orders + list_staff_orders
        P->>DB: WHERE status AND payment_name AND payment_status AND created_at AND total AND ILIKE fold
        DB-->>P: Trang 20, created_at DESC
        P-->>S: Dòng đơn
        S-->>R: Nhãn VND, ngày/giờ, today_hcm, phân trang
        alt HX-Request
            R-->>NV: Fragment results + OOB count
        else Full page
            R-->>NV: HTML list no-store / empty message
        end
    end
```
