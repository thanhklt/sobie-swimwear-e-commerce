# Nhân viên hủy đơn

`POST /api/v1/ordering/staff/orders/{code}/cancel`

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.staff_router
    participant S as ordering.service
    participant P as ordering.repository
    participant K as inventory.service
    participant M as promotion.service
    participant DB as PostgreSQL
    NV->>R: POST lý do hủy
    R->>R: EMPLOYEE, Origin, StaffCancelBody tối đa 500 ký tự
    alt Lý do trống hoặc quá dài
        R-->>NV: 303, lỗi tại ô lý do, đơn giữ nguyên
    else Lý do hợp lệ
        R->>S: cancel_order_by_staff
        S->>P: get_order_by_code FOR UPDATE
        alt Đang giao, đã giao, giao lỗi hoặc đã hủy
            S-->>R: Từ chối, không hoàn tồn, không hoàn lượt
        else Chưa xử lý, Đã xác nhận hoặc Chờ lấy hàng
            S->>P: cancel_order sang CANCELLED
            S->>K: restore_failed_delivery_stock
            S->>M: refund_promotion từng khóa voucher và hóa đơn
            S->>P: add_status_history kèm lý do
            alt Hoàn tồn, hoàn lượt hoặc lịch sử lỗi
                DB-->>S: rollback toàn bộ
                R-->>NV: Hủy đơn không thành công
            else Thành công
                DB-->>R: commit
                R-->>NV: 303 chi tiết, đơn Đã hủy
            end
        end
    end
```
