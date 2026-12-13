# UC-30 — POST /portal/promotion/promotions/home-order (Sắp xếp hàng loạt thứ tự Voucher trên trang chủ)

Biểu mẫu gửi home_order_version nhận khi tải hộp thoại cùng danh sách `promotion_id` theo thứ tự từ trên xuống (`1..N`). Các voucher `CODE` không nằm trong danh sách được gỡ thứ tự (`NULL`).

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.home_vouchers
    participant P as promotion.repository.promotions
    participant DB as PostgreSQL
    participant Cache as catalog.facade
    participant Redis
    NV->>R: POST /portal/promotion/promotions/home-order (promotion_id[], home_order_version, return_to)
    R->>R: Kiểm tra phiên Nhân viên, Origin, HomeVoucherOrderForm và làm sạch return_to
    R->>S: reorder_home_vouchers(db, promotion_ids, home_order_version)
    S->>S: Chuẩn hóa danh sách mã KM-xxxx và chặn trùng lặp qua HomeVoucherOrderBatch
    alt Mã sai định dạng hoặc trùng lặp
        S-->>R: PromotionValidationError
        R-->>NV: 303 Redirect về return_to kèm thông báo lỗi
    else Danh sách định dạng hợp lệ
        S->>P: create_a_promotion_lock(db) trong transaction
        S->>P: read_promotion_home_orders(db)
        P->>DB: Đọc mã và vị trí hiện tại của voucher đã ghim
        P-->>S: Danh sách đã ghim
        break Thiếu phiên bản hoặc phiên bản đã thay đổi
            S-->>R: Rollback và báo cần tải lại danh sách
            R-->>NV: 303 Redirect về return_to kèm cảnh báo
        end
        S->>P: update_promotions_home_order_no(db, promotion_ids)
        P->>DB: Kiểm tra mọi promotion_id đều tồn tại và có promotion_type = 'CODE'
        alt Có mã không tồn tại hoặc không phải voucher CODE
            DB-->>P: Số bản ghi khớp < tổng số mã gửi lên
            S-->>R: Rollback transaction và ném PromotionValidationError
            R-->>NV: 303 Redirect về return_to kèm lỗi
        else Mọi mã đều là voucher CODE hợp lệ
            P->>DB: UPDATE promotion_home_order_no = NULL cho các voucher không còn được chọn
            P->>DB: UPDATE promotion_home_order_no = 1..N theo đúng thứ tự danh sách
            S->>DB: COMMIT
            S->>Cache: invalidate_home_vouchers()
            Cache->>Redis: DEL catalog:home_vouchers
            R-->>NV: 303 Redirect về return_to kèm thông báo đã lưu thứ tự
        end
    end
    Note over S,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
