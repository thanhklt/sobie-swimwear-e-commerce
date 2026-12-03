# UC-28 / UC-29 / UC-30 — Kết thúc / Ngừng chương trình

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant P as Promotion Repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/promotions/{promotion_id}/end
    R->>R: Kiểm tra phiên Nhân viên, Origin, PromotionIdParams và lọc return_to an toàn
    R->>S: end_promotion(db, promotion_id)
    S->>P: end_promotion(db, promotion_id)
    P->>DB: UPDATE promotion SET status = DISABLED WHERE ENABLED (CASCADE bảng con)
    DB-->>P: promotion_type hoặc None
    alt Không tồn tại hoặc đã kết thúc
        R-->>NV: HTTP 303 /admin/promotions?error=...
    else Ngừng thành công
        opt Đổi cache công khai sau commit
            S->>S: PRODUCT → invalidate_product_list · CODE → invalidate_home_vouchers
        end
        R-->>NV: HTTP 303 về /admin/promotions giữ nguyên bộ lọc sạch (kind, date_from, date_to)
    end
```
