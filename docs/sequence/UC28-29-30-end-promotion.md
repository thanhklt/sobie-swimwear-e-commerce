# UC-28 / UC-29 / UC-30 — Kết thúc / Ngừng chương trình

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.management
    participant P as promotion.repository.promotions
    participant DB as PostgreSQL
    NV->>R: POST /portal/promotion/promotions/{promotion_id}/end
    R->>R: Kiểm tra phiên Nhân viên, Origin, PromotionIdParams, PromotionEndForm và lọc return_to an toàn
    R->>S: end_promotion(db, promotion_id)
    S->>P: update_a_promotion_to_disabled(db, promotion_id)
    P->>DB: UPDATE promotion SET status = DISABLED WHERE ENABLED (CASCADE bảng con)
    DB-->>P: promotion_type hoặc None
    alt Không tồn tại hoặc đã kết thúc
        R-->>NV: HTTP 303 /portal/promotion/promotions?error=...
    else Ngừng thành công
        opt Đổi cache công khai sau commit
            S->>S: PRODUCT → invalidate_product_list · CODE → invalidate_home_vouchers
        end
        R-->>NV: HTTP 303 về /portal/promotion/promotions giữ nguyên bộ lọc sạch (kind, date_from, date_to)
    end
```
