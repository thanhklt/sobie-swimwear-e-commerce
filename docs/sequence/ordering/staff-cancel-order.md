# Nhân viên hủy đơn

`POST /portal/ordering/orders/{order_code}/cancel` (`employee_cancel_order`)

UC-22 Main 3–4; E3; AC-8–AC-11, AC-13. Form gồm `reason` và `next` (đường dẫn danh sách đơn khi hủy từ danh sách).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as ordering.routers.portal_orders
    participant S as ordering.services.cancellation
    participant P as ordering.repository.orders
    participant K as inventory.facade → services
    participant M as promotion.facade
    participant SF as shipping.facade
    participant GHTK as Shipping Simulator (GHTK :8001)
    participant DB as PostgreSQL
    NV->>R: POST lý do hủy (+ next)
    R->>R: EMPLOYEE, OrderCodeParams
    R->>S: cancel_order(code, actor, reason)
    S->>S: EmployeeCancellation: 1–500 ký tự
    alt Lý do trống hoặc quá 500 ký tự
        S-->>R: CancellationReasonError ("Vui lòng nhập lý do hủy." / "Lý do hủy tối đa 500 ký tự.")
        R->>R: _render_orders(bộ lọc/trang từ next + selected={code})
        Note over R: Gọi list_staff_orders + get_staff_order như GET /portal/ordering/orders
        R-->>NV: 422 trang danh sách đang xem, chi tiết đơn bên phải, mở lại hộp thoại hủy kèm lỗi, giữ nội dung đã nhập
    else Lý do hợp lệ
        S->>P: read_a_order_for_update FOR UPDATE
        alt Không có đơn
            R-->>NV: 404 Không tìm thấy đơn hàng
        else Đang giao, đã giao, giao lỗi hoặc đã hủy
            S-->>R: CancellationError(code)
            R-->>NV: 303 ?cancel_error=code
        else Chưa xử lý, Đã xác nhận hoặc Chờ lấy hàng
            S->>K: restore_failed_delivery_stock
            S->>M: refund_promotion (voucher hoặc khuyến mãi hóa đơn)
            S->>P: Đổi Đã hủy + lịch sử kèm lý do
            opt Trạng thái trước hủy là Chờ lấy hàng (AWAITING_PICKUP)
                S->>SF: notify_order_cancelled(code)
                SF->>GHTK: POST /api/shipments/{code}/cancel (Bearer token)
            end
            alt Hoàn tồn, hoàn lượt, lịch sử hoặc đồng bộ GHTK lỗi
                DB-->>S: rollback toàn bộ
                R-->>NV: 303 ?cancel_error=failed
            else Thành công
                DB-->>R: commit
                R-->>NV: 303 ?notice=cancelled
            end
        end
    end
    Note over R,NV: Đích 303: /portal/ordering/orders + bộ lọc/trang lấy từ next (chỉ nhận đường dẫn /portal/ordering/orders, không scheme/host) + selected={code}; next sai hoặc thiếu thì /portal/ordering/orders?selected={code}
```
