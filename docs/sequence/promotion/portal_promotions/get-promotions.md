# UC-28 / UC-29 / UC-30 — Danh sách, bộ lọc và sắp xếp chương trình khuyến mãi

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as promotion.routers.portal_promotions
    participant CS as promotion.services.campaigns
    participant L as promotion.services.listing
    participant C as promotion.services._common
    participant HV as promotion.services.home_vouchers
    participant CR as promotion.repository.campaigns
    participant PR as promotion.repository.promotions
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant CV as catalog.repository.variants
    participant DB as PostgreSQL
    B->>R: promotion_admin() — GET /portal/promotion/promotions
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, _employee_only = require_roles(EMPLOYEE)
    R->>L: parse_filter_dates(valid_kind, date_from, date_to)
    R->>L: normalise_list_filters(valid_kind, campaign, q, status, home, sort)
    R->>L: list_promotions(session_factory, fetch_kind)
    rect rgb(240, 245, 250)
        Note over L,DB: transaction(db) chỉ đọc
        L->>PR: read_promotions(db, promotion_type)
        PR->>DB: read_promotions() — SELECT promotion JOIN campaign và bảng con theo loại
        opt Có khuyến mãi sản phẩm
            L->>CL: get_products_by_keys(db, product_keys)
            CL->>CPR: read_products_by_keys(db, product_keys)
            CPR->>DB: read_products_by_keys() — SELECT product kèm ảnh đầu
            L->>CL: get_product_variant_prices(db, product_keys)
            CL->>CV: read_variants_prices_for_products(db, product_keys)
            CV->>DB: read_variants_prices_for_products() — SELECT size và giá bán
        end
    end
    loop Mỗi dòng
        L->>L: display_status(row, now)
        L->>C: _build_product_price_details(prices, pct) và _voucher_is_eligible_for_home(...)
    end
    L-->>R: list PromotionView
    R->>L: list_selectable_products(session_factory)
    L->>CL: active_products_for_promotion(db)
    CL->>CPR: read_products_for_promotion(db)
    CPR->>DB: read_products_for_promotion() — SELECT product ACTIVE kèm danh mục, ảnh, bộ sưu tập
    CPR->>CV: read_variants_prices_for_products(db, product_keys)
    CV->>DB: read_variants_prices_for_products() — SELECT size và giá bán
    R->>L: filter_promotions_by_date(rows, filter_from, filter_to)
    R->>L: filter_and_sort_promotions(rows, campaign, q, status, home, sort, product_names)
    R->>CS: list_campaigns(session_factory)
    CS->>CR: read_campaigns(db)
    CR->>DB: read_campaigns() — SELECT campaign kèm tổng số chương trình con
    alt Accept application/json
        opt kind=CODE
            R->>HV: voucher_home_order_version(all_rows)
        end
        R-->>B: 200 JSON PromotionList (promotions, campaigns), no-store
    else Trang HTML
        R->>L: list_open_product_promotion_windows(session_factory)
        L->>PR: read_product_promotions_open_windows(db, now)
        PR->>DB: read_product_promotions_open_windows() — SELECT product_promotion JOIN campaign chưa kết thúc
        R-->>B: 200 promotion/portal/promotions/list.html, no-store
    end
```
