# Xác nhận đơn hàng nhân viên

`POST /admin/orders/{order_code}/confirm`

UC-23 Main 13–16; AC-1–AC-5, AC-7–AC-8. Cache: `Cache-Control: no-store`. Form có `next` khi bấm từ danh sách đơn.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant S as ordering.staff_portal_service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/orders/{code}/confirm (+ next)
    R->>R: EMPLOYEE; Origin; OrderCodeParams
    R->>S: confirm_order(session_factory, code, employee_key)
    S->>P: get_order_by_code FOR UPDATE
    alt Không tìm thấy / không PENDING / QR chưa PAID
        S-->>R: LookupError hoặc ValueError
        R-->>NV: 303 ?error=not_found|not_pending|unpaid_qr
    else Hợp lệ
        S->>P: confirm_order UPDATE PENDING to CONFIRMED
        alt UPDATE không đổi đúng 1 dòng
            S-->>R: RuntimeError
            R-->>NV: 303 ?error=confirm_failed
        else Đổi 1 dòng
            S->>P: add_status_history EMPLOYEE (ORM)
            P->>DB: commit trong transaction
            S-->>R: CONFIRMED
            R-->>NV: 303 ?notice=confirmed
        end
    end
    Note over R,NV: Đích 303: /admin/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /admin/orders, không scheme/host) + selected={code}; next sai hoặc thiếu thì /admin/orders?selected={code}
```
