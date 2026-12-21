# UC-28 / UC-29 / UC-30 — POST /api/v1/portal/promotion/promotions/validate

Kiểm tra form tạo khuyến mãi trước popup xác nhận (UC-28 khuyến mãi sản phẩm, UC-29 khuyến mãi hóa đơn, UC-30 voucher); không ghi DB, không khóa advisory. Form `PromotionForm`; nhánh theo lô khi có `product_batch` hoặc nhiều `product_id` (giao diện luôn gửi `product_batch` cho loại PRODUCT; một `product_id` không kèm `product_batch` là giao thức cũ). Mã sản phẩm được in hoa; mã voucher giữ nguyên hoa/thường, tra trùng không phân biệt hoa thường. Cache: `Cache-Control: no-store`, `Vary: HX-Request`, `Referrer-Policy: strict-origin`. Lỗi `ValueError` / `KeyError` / `ArithmeticError` khác trả 422 `errors._form`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as promotion.routers.api_portal_promotions
    participant M as promotion.services.management
    participant CR as promotion.repository.campaigns
    participant PR as promotion.repository.promotions
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant CV as catalog.repository.variants
    participant C as promotion.services._common
    participant DB as PostgreSQL
    B->>R: promotion_validate() — POST /api/v1/portal/promotion/promotions/validate
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>R: _same_origin(request)
    opt Origin không hợp lệ
        R-->>B: 403 JSON PromotionFieldErrors _form
    end
    R->>R: body.service_form()
    alt Có product_ids (theo lô)
        R->>M: product_batch(session_factory, form, save=False)
        M->>M: _normalise_promotion_form(form kèm từng product_id)
        rect rgb(240, 245, 250)
            Note over M,DB: transaction(db), không khóa advisory
            M->>CR: read_a_campaign_by_id(db, campaign_id)
            CR->>DB: read_a_campaign_by_id() — SELECT campaign ENABLED chưa kết thúc
            loop Mỗi sản phẩm
                M->>M: _validate_promotion_references(db, item)
                alt Loại PRODUCT
                    M->>CL: active_product_key(db, product_id)
                    CL->>CPR: read_a_product_active_key(db, product_id)
                    CPR->>DB: read_a_product_active_key() — SELECT product_key WHERE ACTIVE
                    M->>PR: read_a_product_promotion_conflict(db, product_key, campaign_start_date, campaign_end_date)
                    PR->>DB: read_a_product_promotion_conflict() — SELECT product_promotion JOIN campaign trùng khoảng thời gian
                else Loại CODE
                    M->>PR: read_a_code_promotion_exists(db, code)
                    PR->>DB: read_a_code_promotion_exists() — SELECT code_promotion theo lower(code) LIMIT 1
                end
            end
            opt Có xung đột
                M-->>R: raise ProductConflicts
            end
            M->>CL: get_product_variant_prices(db, product_keys)
            CL->>CV: read_variants_prices_for_products(db, product_keys)
            CV->>DB: read_variants_prices_for_products() — SELECT size và giá bán theo sản phẩm
            M->>C: _build_product_price_details(prices, discount_percentage)
        end
        M-->>R: previews theo product_id
        R-->>B: 200 JSON PromotionBatchPreview
    else Một chương trình
        R->>M: validate_promotion(session_factory, form)
        M->>M: _normalise_promotion_form(form) và gom lỗi trường
        opt Cần kiểm tra chiến dịch, product_id hoặc code
            rect rgb(240, 245, 250)
                Note over M,DB: transaction(db), không khóa advisory
                M->>CR: read_a_campaign_by_id(db, campaign_id)
                CR->>DB: read_a_campaign_by_id() — SELECT campaign ENABLED chưa kết thúc
                M->>M: _validate_promotion_references(db, item)
                alt Loại PRODUCT
                    M->>CL: active_product_key(db, product_id)
                    CL->>CPR: read_a_product_active_key(db, product_id)
                    CPR->>DB: read_a_product_active_key() — SELECT product_key WHERE ACTIVE
                    M->>PR: read_a_product_promotion_conflict(db, product_key, campaign_start_date, campaign_end_date)
                    PR->>DB: read_a_product_promotion_conflict() — SELECT product_promotion JOIN campaign trùng khoảng thời gian
                else Loại CODE
                    M->>PR: read_a_code_promotion_exists(db, code)
                    PR->>DB: read_a_code_promotion_exists() — SELECT code_promotion theo lower(code) LIMIT 1
                end
                opt PRODUCT không có lỗi
                    M->>CL: get_product_variant_prices(db, product_keys)
                    CL->>CV: read_variants_prices_for_products(db, product_keys)
                    CV->>DB: read_variants_prices_for_products() — SELECT size và giá bán theo sản phẩm
                    M->>C: _build_product_price_details(prices, discount_percentage)
                    M->>M: _format_price_range(min, max)
                end
            end
        end
        M-->>R: data kèm price_summary hoặc raise PromotionValidationErrors
        R-->>B: 200 JSON PromotionValidation
    end
    opt ProductConflicts
        R-->>B: 409 JSON PromotionConflicts
    end
    opt PromotionValidationError(s), ValueError, KeyError, ArithmeticError
        R-->>B: 422 JSON PromotionFieldErrors
    end
```
