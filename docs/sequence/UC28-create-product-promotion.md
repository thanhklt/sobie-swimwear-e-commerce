# UC-28 — Tạo khuyến mãi sản phẩm

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant CF as Catalog Facade
    participant P as Promotion Repository
    participant DB as PostgreSQL
    NV->>R: POST /admin/promotions/validate
    R->>R: Kiểm tra phiên Nhân viên, Origin và giải mã UTF-8
    R->>S: validate_promotion(db, PRODUCT)
    S->>S: Chuẩn hóa trường và gom lỗi theo từng trường (PromotionCreate)
    opt Mã sản phẩm hợp lệ cú pháp
        S->>CF: active_product_key(db, product_id)
        CF->>DB: Đọc catalog.product (ACTIVE)
        DB-->>CF: product_key hoặc None
        S->>P: product_has_active_promotion(db, product_key)
        P->>DB: Đọc promotion.product_promotion (ENABLED)
        S->>CF: get_product_variant_prices(db, [product_key])
        CF->>DB: Đọc giá bán theo size đang ACTIVE
        S->>S: Tính giá sau giảm ROUND_HALF_UP theo từng size
    end
    alt Thiếu, sai hoặc sản phẩm đang khuyến mãi
        R-->>NV: HTTP 422 JSON errors theo từng trường
    else Hợp lệ
        R-->>NV: HTTP 200 valid + price_summary (giá gốc và giá sau giảm) — hiện popup xác nhận
        alt Nhân viên hủy
            NV->>NV: Giữ nguyên dữ liệu form, không lưu
        else Nhân viên xác nhận
            NV->>R: POST /admin/promotions/create
            R->>S: create_promotion(db, PRODUCT)
            S->>P: acquire_promotion_lock(db) trong transaction
            S->>CF: Kiểm tra lại sản phẩm đang bán
            S->>P: Kiểm tra lại sản phẩm chưa có khuyến mãi đang bật
            S->>P: create_promotion(db, data)
            P->>DB: INSERT promotion + product_promotion trong cùng transaction
            S->>CF: invalidate_product_list() sau commit
            DB-->>R: KM-xxxx
            R-->>NV: HTTP 303 /admin/promotions
        end
    end
```