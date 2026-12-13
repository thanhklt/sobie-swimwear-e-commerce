# UC-29 / UC-30 — Tạo khuyến mãi hóa đơn hoặc voucher

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant RA as promotion.routers.api_portal_promotions
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.management
    participant P as promotion.repository.promotions
    participant DB as PostgreSQL
    NV->>RA: POST /api/v1/portal/promotion/promotions/validate
    RA->>RA: Kiểm tra phiên Nhân viên, Origin và đọc form qua PromotionForm
    RA->>S: validate_promotion(db, ORDER hoặc CODE)
    S->>S: Chuẩn hóa trường (kèm home_order_no nếu CODE), mã voucher in hoa và gom lỗi theo từng trường
    opt Là CODE và mã hợp lệ cú pháp
        S->>P: read_a_code_promotion_exists(db, code)
        P->>DB: Kiểm tra trùng mã không phân biệt hoa thường
        DB-->>P: Tồn tại / chưa tồn tại
    end
    alt Dữ liệu chưa hợp lệ hoặc trùng mã
        RA-->>NV: HTTP 422 JSON errors theo từng trường, không hiện popup
    else Dữ liệu hợp lệ
        RA-->>NV: HTTP 200 valid — hiện popup tóm tắt để xác nhận
        alt Nhân viên hủy
            NV->>NV: Giữ nguyên dữ liệu form, không ghi database
        else Nhân viên xác nhận
            NV->>R: POST /portal/promotion/promotions/new
            R->>S: create_promotion(db, ORDER hoặc CODE)
            S->>P: create_a_promotion_lock(db) trong transaction
            S->>S: Kiểm tra lại dữ liệu và tham chiếu
            S->>P: create_a_promotion(db, data)
            P->>DB: INSERT promotion + bảng con; unique index bảo vệ mã voucher
            opt Loại CODE
                S->>S: catalog.invalidate_home_vouchers() sau commit
            end
            DB-->>R: KM-xxxx
            R-->>NV: HTTP 303 /portal/promotion/promotions
        end
    end
```
