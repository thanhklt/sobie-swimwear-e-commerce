# UC-28 — Tạo khuyến mãi sản phẩm

## Gửi một mã sản phẩm theo giao thức cũ

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant RA as promotion.routers.api_portal_promotions
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.management
    participant CF as Catalog Facade
    participant P as promotion.repository.promotions
    participant DB as PostgreSQL
    NV->>RA: POST /api/v1/portal/promotion/promotions/validate
    RA->>RA: Kiểm tra phiên Nhân viên, Origin và đọc form qua PromotionForm
    RA->>S: validate_promotion(db, PRODUCT)
    S->>S: Chuẩn hóa trường và gom lỗi theo từng trường (PromotionCreate)
    opt Mã sản phẩm hợp lệ cú pháp
        S->>CF: active_product_key(db, product_id)
        CF->>DB: Đọc catalog.product (ACTIVE)
        DB-->>CF: product_key hoặc None
        S->>P: read_a_product_promotion_exists_for_product(db, product_key)
        P->>DB: Đọc promotion.product_promotion (ENABLED)
        S->>CF: get_product_variant_prices(db, [product_key])
        CF->>DB: Đọc giá bán theo size đang ACTIVE
        S->>S: Tính giá sau giảm ROUND_HALF_UP theo từng size
    end
    alt Thiếu, sai hoặc sản phẩm đang khuyến mãi
        RA-->>NV: HTTP 422 JSON errors theo từng trường
    else Hợp lệ
        RA-->>NV: HTTP 200 valid + price_summary (giá gốc và giá sau giảm) — hiện popup xác nhận
        alt Nhân viên hủy
            NV->>NV: Giữ nguyên dữ liệu form, không lưu
        else Nhân viên xác nhận
            NV->>R: POST /portal/promotion/promotions/new
            R->>S: create_promotion(db, PRODUCT)
            S->>P: create_a_promotion_lock(db) trong transaction
            S->>CF: Kiểm tra lại sản phẩm đang bán
            S->>P: Kiểm tra lại sản phẩm chưa có khuyến mãi đang bật
            S->>P: create_a_promotion(db, data)
            P->>DB: INSERT promotion + product_promotion trong cùng transaction
            S->>CF: invalidate_product_list() sau commit
            DB-->>R: KM-xxxx
            R-->>NV: HTTP 303 /portal/promotion/promotions
        end
    end
```

## Chọn một hoặc nhiều sản phẩm trên giao diện

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant RA as promotion.routers.api_portal_promotions
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.management
    participant C as Catalog Facade
    participant P as promotion.repository.promotions
    participant D as PostgreSQL
    NV->>RA: POST /api/v1/portal/promotion/promotions/validate (product_batch, product_id lặp, mức giảm)
    RA->>S: product_batch(save=False) sau kiểm tra phiên và Origin
    S->>S: Kiểm tra danh sách, trùng mã và mức giảm
    loop Từng sản phẩm
        S->>C: active_product_key
        S->>P: read_a_product_promotion_exists_for_product
    end
    S->>C: get_product_variant_prices cho toàn bộ lựa chọn
    S-->>RA: Giá gốc và giá sau giảm ROUND_HALF_UP từng size
    RA-->>NV: 200 products, 409 conflicts hoặc 422 errors
    NV->>NV: Xem giá và tiền tiết kiệm theo size, quay lại hoặc tiếp tục xác nhận
    opt Đóng khi đã chọn sản phẩm
        NV->>NV: Tiếp tục chỉnh sửa hoặc hủy lựa chọn mà không gửi yêu cầu tạo
    end
    NV->>R: POST /portal/promotion/promotions/new
    R->>S: product_batch(save=True) sau kiểm tra phiên và Origin
    S->>P: create_a_promotion_lock trong một giao dịch
    S->>C: Kiểm tra lại từng sản phẩm đang bán
    S->>P: Kiểm tra lại xung đột
    loop Một chương trình mỗi sản phẩm
        S->>P: create_a_promotion
        P->>D: INSERT promotion và product_promotion
    end
    alt Lỗi bất kỳ
        S->>D: Rollback toàn bộ
        R-->>NV: JSON 409 và danh sách mã xung đột hoặc 422 nếu sai dữ liệu (303 với form HTML)
        NV->>NV: Giữ popup và mức giảm, bỏ chọn mã xung đột, xem lại các mã còn lại
    else Thành công
        S->>D: Commit
        S->>C: invalidate_product_list một lần
        R-->>NV: JSON 200 chứa URL về tab sản phẩm kèm số chương trình (303 với form HTML)
    end
```
