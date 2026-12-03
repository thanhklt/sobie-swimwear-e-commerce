# UC-28 / UC-29 / UC-30 — Kết thúc chương trình

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant P as Promotion Repository
    participant DB as PostgreSQL
    participant Cache as catalog.facade
    participant Redis
    NV->>R: POST /admin/promotions/{id}/end
    R->>R: Kiểm tra phiên Nhân viên và Origin
    R->>S: end_promotion(id)
    S->>P: Tắt chương trình chưa kết thúc
    P->>DB: UPDATE status = DISABLED
    DB-->>P: Loại của bản ghi đã cập nhật (nếu có)
    S->>DB: COMMIT
    alt Đã kết thúc PRODUCT
        S->>Cache: invalidate_product_list()
        Cache->>Redis: DEL catalog:products
    else Đã kết thúc CODE
        S->>Cache: invalidate_home_vouchers()
        Cache->>Redis: DEL catalog:home_vouchers
    end
    S-->>R: Kết quả kết thúc chương trình
    R-->>NV: Danh sách và trạng thái mới
    Note over S,Redis: Rollback bỏ qua DEL. DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
