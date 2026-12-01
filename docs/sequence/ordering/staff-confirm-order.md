# Xác nhận đơn hàng

`POST /api/v1/ordering/staff/orders/{code}/confirm`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant DB as PostgreSQL
    NV->>R: POST /orders/{code}/confirm
    R->>R: EMPLOYEE và Origin cùng nguồn
    R->>S: confirm_order(code, account_key)
    S->>P: get_order_by_code FOR UPDATE
    P->>DB: Khóa dòng đơn
    alt Không còn Chưa xử lý
        S-->>R: ValueError trạng thái hiện tại
        R-->>NV: 303 chi tiết, báo lỗi
    else QR chưa thanh toán
        S-->>R: "Đơn chưa được thanh toán"
        R-->>NV: 303 chi tiết, không đổi trạng thái
    else Chưa xử lý và được phép
        S->>P: confirm_order PENDING sang CONFIRMED
        S->>P: add_status_history nguồn EMPLOYEE
        P->>DB: UPDATE + INSERT lịch sử
        alt Lỗi lưu
            DB-->>S: rollback
            S-->>R: Xác nhận không thành công
        else Thành công
            DB-->>R: commit
            R-->>NV: 303 chi tiết, đã xác nhận, chưa lên trang vận chuyển
        end
    end
```
