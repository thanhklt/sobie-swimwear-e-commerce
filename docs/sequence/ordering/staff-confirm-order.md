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
    NV->>R: POST /admin/orders/{order_code}/confirm (+ next)
    R->>R: EMPLOYEE; Origin; OrderCodeParams
    R->>S: confirm_order(session_factory, code, employee_key)
    S->>P: get_order_by_code FOR UPDATE
    alt Không tìm thấy / không PENDING / QR chưa PAID
        S-->>R: LookupError hoặc ValueError
        R-->>NV: 303 ?error=not_found|not_pending|unpaid_qr
    else Hợp lệ
        S->>P: confirm_order UPDATE PENDING to CONFIRMED
        opt UPDATE đổi đúng một dòng
            S->>P: add_status_history EMPLOYEE (ORM)
        end
        alt UPDATE sai số dòng hoặc lưu DB thất bại
            S->>DB: ROLLBACK
            S-->>R: RuntimeError hoặc SQLAlchemyError
            R-->>NV: 303 ?error=confirm_failed
        else Lưu thành công
            S->>DB: COMMIT
            S-->>R: CONFIRMED
            R-->>NV: 303 ?notice=confirmed
        end
    end
    Note over R,NV: Đích 303: /admin/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /admin/orders, không scheme/host) + selected={code}; next sai hoặc thiếu thì /admin/orders?selected={code}
```
