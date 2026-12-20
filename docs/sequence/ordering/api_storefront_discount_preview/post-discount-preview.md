# UC-31 — POST /api/v1/storefront/ordering/discount-preview

Xem trước ưu đãi trên ngăn giỏ và trang checkout (`ordering_discount_preview`). UC-31 AC-1–AC-8, AC-12; dùng lại `build_checkout_quote` của UC-19/UC-20, không tạo đơn và không ghi DB. Form `DiscountPreviewForm`: `voucher_code` (hoặc `voucher`); khách vãng lai gửi thêm các cặp `variant_key`/`quantity` (tối đa 100 cặp, số lượng 1–2 147 483 647). Origin được `SessionMiddleware` kiểm tra trước (sai thì 403). Trả JSON `DiscountPreview`, cache `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (JS giỏ / checkout)
    participant Router as ordering.routers.api_storefront_discount_preview
    participant Service as ordering.services.checkout
    participant ShopCarts as shopping.services.carts
    participant ShopCartRepo as shopping.repository.carts
    participant CatLookups as catalog.services.lookups
    participant CatStock as catalog.services.stock
    participant CatVariantsRepo as catalog.repository.variants
    participant PromoDiscounts as promotion.services.discounts
    participant PromoRepo as promotion.repository.promotions
    participant IdAccounts as identity.services.accounts
    participant IdAccountsRepo as identity.repository.accounts
    participant DB as PostgreSQL

    Browser->>Router: discount_preview() — POST /api/v1/storefront/ordering/discount-preview
    Note over Router: DiscountPreviewForm sai trả 422. SessionMiddleware đã gắn request.state.auth_session
    Router->>Router: _require_customer(request)
    alt Vai trò khác Khách hàng
        Router-->>Browser: SessionAccessError 403
    else Khách vãng lai
        alt Content-Type khác application/x-www-form-urlencoded
            Router-->>Browser: 400 JSON ErrorMessage "Dữ liệu giỏ hàng không hợp lệ."
        end
        Router->>ShopCarts: normalize_guest_quantities(form.guest_items())
        ShopCarts-->>Router: dict[variant_key, quantity]
    end
    Router->>Service: preview_cart_discount(session_factory, account_key | None, voucher_code, guest_quantities)
    Service->>Service: build_checkout_quote(session_factory, account_key, voucher_code, guest_quantities)
    Note over Service,DB: session_factory() — chỉ đọc, không mở transaction, không ghi DB
    alt Khách vãng lai
        Service->>ShopCarts: _cart_lines(db, guest_quantities)
    else Khách hàng
        Service->>ShopCarts: get_checkout_items(db, account_key)
        ShopCarts->>ShopCartRepo: read_cart_item_quantities(db, account_key)
        ShopCartRepo->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        DB-->>ShopCartRepo: rows
        ShopCartRepo-->>ShopCarts: dict[variant_key, quantity]
        ShopCarts->>ShopCarts: _cart_lines(db, quantities)
    end
    ShopCarts->>CatLookups: get_cart_variants(db, quantities)
    CatLookups->>CatVariantsRepo: read_variants_for_cart(db, variant_keys)
    CatVariantsRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size + ảnh đầu
    DB-->>CatVariantsRepo: rows
    CatVariantsRepo-->>CatLookups: dict[variant_key, row]
    CatLookups-->>ShopCarts: variants
    ShopCarts->>PromoDiscounts: product_promotions_for_products(db, product_keys)
    PromoDiscounts->>PromoRepo: read_promotions_for_products(db, product_keys)
    PromoRepo->>DB: read_promotions_for_products() — SELECT khuyến mãi sản phẩm đang hiệu lực
    DB-->>PromoRepo: rows
    PromoRepo-->>PromoDiscounts: dict[product_key, promotion]
    PromoDiscounts-->>ShopCarts: promotions
    ShopCarts->>CatStock: get_stock(db, variants)
    CatStock->>CatVariantsRepo: read_variants_stock(db, variant_keys)
    CatVariantsRepo->>DB: read_variants_stock() — SELECT variant_quantity
    DB-->>CatVariantsRepo: rows
    CatVariantsRepo-->>CatStock: dict[variant_key, int]
    CatStock-->>ShopCarts: stock
    ShopCarts->>PromoDiscounts: filter_affordable_product_promotions(promotions, product_usages)
    PromoDiscounts-->>ShopCarts: promotions còn đủ hạn mức chiến dịch
    ShopCarts-->>Service: lines
    opt Khách hàng
        Service->>IdAccounts: account_checkout_profile(db, account_key)
        IdAccounts->>IdAccountsRepo: read_a_account_record(db, account_key)
        IdAccountsRepo->>DB: read_a_account_record() — SELECT account JOIN role
        DB-->>IdAccountsRepo: row
        IdAccountsRepo-->>IdAccounts: (account, role) | None
        IdAccounts-->>Service: profile | None
    end
    Service->>ShopCarts: summarize_cart_lines(lines)
    ShopCarts-->>Service: cart_count, subtotal, original_subtotal, product_discount
    opt Giỏ có dòng hợp lệ
        Service->>PromoDiscounts: quote_order_discount(db, subtotal, voucher_code=code, product_lines=...)
        PromoDiscounts->>PromoRepo: read_promotions_eligible_for_order(db, subtotal, now)
        PromoRepo->>DB: read_promotions_eligible_for_order() — SELECT khuyến mãi hóa đơn đủ ngưỡng
        DB-->>PromoRepo: rows
        PromoRepo-->>PromoDiscounts: list[dict]
        opt Có voucher_code
            PromoDiscounts->>PromoRepo: read_a_promotion_by_code(db, normalized_voucher)
            PromoRepo->>DB: read_a_promotion_by_code() — SELECT voucher theo mã
            DB-->>PromoRepo: row
            PromoRepo-->>PromoDiscounts: dict | None
        end
        PromoDiscounts-->>Service: DiscountQuote dict
    end
    opt Khách hàng, có dòng và không dòng nào bị chặn
        Service->>Service: _quote_token(account_key, lines, discount, shipping_fee, code)
    end
    Service-->>Router: quote dict
    Router->>Router: DiscountPreview(...).model_dump(mode="json")
    Router-->>Browser: 200 JSON DiscountPreview, Cache-Control no-store
```
