# UC-30 — POST /portal/promotion/promotions/{promotion_id}/home-order

Biểu mẫu `home_order_no` nhận số nguyên dương hoặc chuỗi trống để gỡ thứ tự.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.home_vouchers
    participant P as promotion.repository.promotions
    participant DB as PostgreSQL
    participant Cache as catalog.facade
    participant Redis
    NV->>R: POST /portal/promotion/promotions/{promotion_id}/home-order
    R->>R: Kiểm tra phiên Nhân viên, Origin và VoucherHomeOrderForm
    R->>S: set_voucher_home_order(db, promotion_id, home_order_no)
    S->>S: Chuẩn hóa và kiểm tra thứ tự
    alt Dữ liệu sai
        S-->>R: PromotionValidationError
        R-->>NV: 303 về danh sách voucher kèm lỗi
    else Dữ liệu hợp lệ
        S->>P: create_a_promotion_lock(db) trong transaction, dùng chung với lưu hàng loạt
        S->>P: update_a_promotion_home_order_no trong transaction
        P->>DB: UPDATE promotion_home_order_no WHERE id khớp và type = CODE
        alt Tìm thấy voucher
            DB-->>P: Mã voucher
            S->>DB: COMMIT
            S->>Cache: invalidate_home_vouchers()
            Cache->>Redis: DEL catalog:home_vouchers
            R-->>NV: 303 về return_to (hoặc /portal/promotion/promotions?kind=CODE) kèm thông báo
        else Mã không có hoặc không phải voucher
            DB-->>P: Không có dòng được cập nhật
            S-->>R: Rollback và báo lỗi
            R-->>NV: 303 về return_to (hoặc danh sách voucher) kèm lỗi
        end
    end
    Note over S,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
