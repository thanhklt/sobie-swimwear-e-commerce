# Xác nhận đơn hàng nhân viên

`POST /portal/ordering/orders/{order_code}/confirm`

UC-23 Main 13–16; AC-1–AC-5, AC-7–AC-8. Cache: `Cache-Control: no-store`. Form có `next` khi bấm từ danh sách đơn.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.staff_orders
    participant P as ordering.repository.orders
    participant DB as PostgreSQL
    NV->>R: POST /portal/ordering/orders/{order_code}/confirm (+ next)
    R->>R: EMPLOYEE; Origin; OrderCodeParams
    R->>S: confirm_order(session_factory, code, employee_key)
    S->>P: read_a_order_by_code FOR UPDATE
    alt Không tìm thấy / không PENDING / QR chưa PAID
        S-->>R: LookupError hoặc ValueError
        R-->>NV: 303 ?error=not_found|not_pending|unpaid_qr
    else Hợp lệ
        S->>P: update_a_order_to_confirmed UPDATE PENDING to CONFIRMED
        opt UPDATE đổi đúng một dòng
            S->>P: create_a_order_status_history EMPLOYEE (ORM)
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
    Note over R,NV: Đích 303: /portal/ordering/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /portal/ordering/orders, không scheme/host) + selected={code}; next sai hoặc thiếu thì /portal/ordering/orders?selected={code}
```
