# Nhân viên hủy đơn

`POST /admin/orders/{order_code}/cancel` (`employee_cancel_order`)

UC-22 Main 3–4; E3; AC-8–AC-11, AC-13. Form gồm `reason` và `next` (đường dẫn danh sách đơn khi hủy từ danh sách).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.cancellation_router
    participant S as ordering.cancellation_service
    participant P as ordering.cancellation_repository
    participant K as inventory.service
    participant M as promotion.facade
    participant DB as PostgreSQL
    NV->>R: POST lý do hủy (+ next)
    R->>R: EMPLOYEE, OrderCodeParams
    R->>S: cancel_order(code, actor, reason)
    S->>S: EmployeeCancellation: 1–500 ký tự
    alt Lý do trống hoặc quá 500 ký tự
        S-->>R: CancellationReasonError ("Vui lòng nhập lý do hủy." / "Lý do hủy tối đa 500 ký tự.")
        R-->>NV: 422 chi tiết đơn, mở popup, giữ nội dung đã nhập
    else Lý do hợp lệ
        S->>P: lock_order FOR UPDATE
        alt Không có đơn
            R-->>NV: 404 Không tìm thấy đơn hàng
        else Đang giao, đã giao, giao lỗi hoặc đã hủy
            S-->>R: CancellationError(code)
            R-->>NV: 303 ?cancel_error=code
        else Chưa xử lý, Đã xác nhận hoặc Chờ lấy hàng
            S->>K: restore_failed_delivery_stock
            S->>M: refund_promotion (voucher hoặc khuyến mãi hóa đơn)
            S->>P: Đổi Đã hủy + lịch sử kèm lý do
            alt Hoàn tồn, hoàn lượt hoặc lịch sử lỗi
                DB-->>S: rollback toàn bộ
                R-->>NV: 303 ?cancel_error=failed
            else Thành công
                DB-->>R: commit
                R-->>NV: 303 ?notice=cancelled
            end
        end
    end
    Note over R,NV: Đích 303: next nếu đúng đường dẫn /admin/orders (không scheme/host), giữ bộ lọc; ngược lại về chi tiết đơn
```
