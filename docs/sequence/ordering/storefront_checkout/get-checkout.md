# UC-19, UC-20 — GET /checkout

Trang thanh toán (`checkout`). UC-19 Main, AC-6, AC-15–AC-20; UC-20 Main; UC-31 (báo giá ưu đãi); điểm quay lại sau đăng nhập trong UC-02 AC-7. Query `voucher` (ưu tiên) hoặc `voucher_code`. Cache: `Cache-Control: no-store`, `Referrer-Policy: strict-origin`. Route khai báo `_PAGE_DEPENDENCIES` (số trên header và tóm tắt tài khoản) nên hai dependency này chạy trước handler.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_checkout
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

    Browser->>Router: checkout() — GET /checkout
    Note over Router: _PAGE_DEPENDENCIES chạy trước: shopping load_header_counts() và identity load_account_summary()
    Router->>Router: _require_customer(request)
    alt Chưa đăng nhập
        Router->>Router: _login_redirect(request, "/checkout")
        Router-->>Browser: 303 → /login?return_url=/checkout
    else Vai trò khác Khách hàng
        Router-->>Browser: SessionAccessError 403
    end
    Router->>Router: _checkout_page(session_factory, request, account_key, voucher=query.voucher_value())
    Router->>Service: build_checkout_quote(session_factory, account_key, voucher_code=voucher)
    Note over Service,DB: session_factory() — chỉ đọc, không mở transaction
    Service->>ShopCarts: get_checkout_items(db, account_key)
    ShopCarts->>ShopCartRepo: read_cart_item_quantities(db, account_key)
    ShopCartRepo->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
    DB-->>ShopCartRepo: rows
    ShopCartRepo-->>ShopCarts: dict[variant_key, quantity]
    ShopCarts->>ShopCarts: _cart_lines(db, quantities)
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
    Service->>IdAccounts: account_checkout_profile(db, account_key)
    IdAccounts->>IdAccountsRepo: read_a_account_record(db, account_key)
    IdAccountsRepo->>DB: read_a_account_record() — SELECT account JOIN role
    DB-->>IdAccountsRepo: row
    IdAccountsRepo-->>IdAccounts: (account, role) | None
    IdAccounts-->>Service: profile | None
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
    opt Có dòng và không dòng nào bị chặn
        Service->>Service: _quote_token(account_key, lines, discount, shipping_fee, code)
    end
    Service-->>Router: quote dict (lines, quote_token, total_price, profile, ...)
    Router-->>Browser: 200 ordering/storefront/checkout/page.html
```
