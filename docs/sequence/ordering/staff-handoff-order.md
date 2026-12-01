# Bàn giao vận chuyển từ chi tiết đơn

`POST /api/v1/ordering/staff/orders/{code}/handoff`

Trang `/admin/shipping` giữ nguyên và vẫn gọi cùng `ordering.service.handoff_order`.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: POST /orders/{code}/handoff
    R->>R: EMPLOYEE và Origin cùng nguồn
    R->>S: handoff_order(code, account_key)
    S->>P: UPDATE CONFIRMED sang AWAITING_PICKUP
    P->>DB: UPDATE có điều kiện + INSERT lịch sử EMPLOYEE
    alt Đơn đã xác nhận
        DB-->>R: commit
        R-->>NV: 303 chi tiết, đơn Chờ lấy hàng
    else Không đúng trạng thái
        S->>P: Đọc trạng thái hiện tại
        S-->>R: ValueError kèm nhãn trạng thái
        R-->>NV: 303 chi tiết, đơn không đổi
    else Không có đơn
        S-->>R: LookupError không tìm thấy đơn
        R-->>NV: Thông báo khác với lỗi trạng thái
    end
```
