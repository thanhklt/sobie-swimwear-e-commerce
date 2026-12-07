# Danh sách đơn hàng nhân viên

`GET /admin/orders`

UC-23 Main 1–12; 2a; AC-6, AC-9–AC-24. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant S as ordering.staff_portal_service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: GET /admin/orders?status&payment_method&preset&amount_preset&q&page
    R->>R: EMPLOYEE; validate StaffOrdersQuery
    Note over R: Bỏ qua payment_status, notice, error, cancel_error khi validate
    Note over R: preset/amount != custom bỏ qua date_*/amount_* sót
    R->>R: Thông báo kết quả xác nhận/hủy từ notice, error, cancel_error
    alt Khoảng tùy chỉnh không hợp lệ
        R->>S: empty_staff_orders_page(filters đã nhập)
        R-->>NV: HTML form + lỗi; không truy vấn DB
    else Hợp lệ
        R->>S: list_staff_orders(session_factory, ...)
        S->>S: Bounds HCM; future date; order_total_price
        S->>P: count_staff_orders
        S->>S: Kẹp page vào [1, page_count]
        S->>P: list_staff_orders
        P->>DB: WHERE status AND payment_name AND created_at AND total AND ILIKE fold
        DB-->>P: Trang, created_at DESC
        P-->>S: Dòng đơn
        S-->>R: Nhãn VND, ngày/giờ, phân trang
        alt HX-Request
            R-->>NV: Fragment results (form Xác nhận có next = URL danh sách hiện tại)
        else Full page
            R-->>NV: HTML list no-store / empty message
        end
    end
```
