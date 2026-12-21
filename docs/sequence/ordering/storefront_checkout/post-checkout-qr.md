# UC-20 — POST /checkout/qr

Đặt hàng QR (`checkout_qr`). UC-20 Main, AC-1, AC-3, AC-6–AC-8, AC-10–AC-13; UC-19 AC-20 (giai đoạn 1 chỉ COD). Hiện `Config.QR_PAYMENT_ENABLED = False` nên mọi yêu cầu của Khách hàng đều trả 409 và không tạo đơn; nhánh cờ bật giữ lại cho giai đoạn có SePay. Form và cách render lỗi giống `post-checkout-cod.md`. Khác COD: luồng QR không so `quote_token`, chỉ so `quoted_subtotal`, `quoted_discount`, `quoted_source` qua `confirm_order_discount`; đơn tạo với phương thức QR và chuyển tới chi tiết đơn để hiện VietQR. Cache: `Cache-Control: no-store`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_checkout
    participant Service as ordering.services.checkout
    participant ShopCarts as shopping.services.carts
    participant ShopCartRepo as shopping.repository.carts
    participant CatStock as catalog.services.stock
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant PromoDiscounts as promotion.services.discounts
    participant CampRepo as promotion.repository.campaigns
    participant PromoRepo as promotion.repository.promotions
    participant OrderRepo as ordering.repository.orders
    participant CatCache as catalog.cache
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: checkout_qr() — POST /checkout/qr
    Note over Router: _PAGE_DEPENDENCIES chạy trước. CheckoutPlaceForm sai trả 422
    Router->>Router: _place_checkout_order(session_factory, request, form, payment_method="qr")
    Router->>Router: _require_customer(request)
    alt Chưa đăng nhập
        Router-->>Browser: 303 → /login?return_url=/checkout
    else Vai trò khác Khách hàng
        Router-->>Browser: SessionAccessError 403
    end
    alt Config.QR_PAYMENT_ENABLED = False (hiện tại)
        Router->>Router: _checkout_page(session_factory, request, account_key, voucher, shipping, error, status_code=409)
        Router->>Service: build_checkout_quote(session_factory, account_key, voucher_code)
        Note over Service,DB: Chuỗi gọi đọc giỏ, catalog, promotion, identity như get-checkout.md
        Service-->>Router: quote dict
        Router-->>Browser: 409 checkout/page.html "Hiện Sobie chỉ hỗ trợ thanh toán khi nhận hàng (COD)."
    end
    Note over Router,Redis: Nhánh dưới chỉ chạy khi bật QR_PAYMENT_ENABLED
    Router->>Service: place_qr_order(session_factory, account_key, shipping, voucher_code, previous_quote)
    Service->>Service: _place_order(session_factory, payment_name="QR", ...)
    alt ShippingInfo không hợp lệ
        Service-->>Router: MissingShippingInfoError
    end
    rect rgb(235, 245, 255)
        Note over Service,DB: session_factory() + transaction(db): khóa giỏ, khóa tồn, tăng lượt KM, trừ tồn, tạo đơn
        Service->>ShopCarts: list_cart_variant_quantities(db, account_key, for_update=True)
        ShopCarts->>ShopCartRepo: read_a_cart_for_update(db, account_key)
        ShopCartRepo->>DB: read_a_cart_for_update() — INSERT cart ON CONFLICT DO NOTHING + SELECT FOR UPDATE
        DB-->>ShopCartRepo: cart_key
        ShopCarts->>ShopCartRepo: read_cart_item_quantities(db, account_key)
        ShopCartRepo->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        DB-->>ShopCartRepo: rows
        ShopCartRepo-->>ShopCarts: dict[variant_key, quantity]
        ShopCarts-->>Service: quantities
        alt Giỏ trống
            Service-->>Router: EmptyCartError
        end
        Service->>CatStock: lock_stock(db, quantities, mode="update")
        CatStock->>CatVariantsRepo: read_variants_stock_for_update(db, variant_keys, mode="update")
        CatVariantsRepo->>DB: read_variants_stock_for_update() — SELECT product FOR UPDATE + SELECT variant FOR UPDATE
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatStock: dict[variant_key, quantity + cost_price]
        CatStock-->>Service: stock
        Service->>CatLookups: get_cart_variants(db, quantities)
        CatLookups->>CatVariantsRepo: read_variants_for_cart(db, variant_keys)
        CatVariantsRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: dict[variant_key, row]
        CatLookups-->>Service: variants
        Service->>PromoDiscounts: product_promotions_for_products(db, sellable product_keys)
        PromoDiscounts->>PromoRepo: read_promotions_for_products(db, product_keys)
        PromoRepo->>DB: read_promotions_for_products() — SELECT khuyến mãi sản phẩm
        DB-->>PromoRepo: rows
        PromoRepo-->>PromoDiscounts: dict
        PromoDiscounts-->>Service: product_promotions
        Service->>PromoDiscounts: filter_affordable_product_promotions(product_promotions, product_usages)
        PromoDiscounts-->>Service: product_promotions còn đủ hạn mức chiến dịch
        loop Mỗi dòng giỏ
            alt Không còn bán hoặc vượt tồn
                Service-->>Router: InsufficientStockError
            end
            Service->>CatStock: get_cost_price(db, variant_key)
            CatStock->>CatVariantsRepo: read_a_variant_cost_price(db, variant_key)
            CatVariantsRepo->>DB: read_a_variant_cost_price() — SELECT variant_cost_price
            DB-->>CatVariantsRepo: Decimal
            CatVariantsRepo-->>CatStock: cost_price
            CatStock-->>Service: cost_price
        end
        Service->>PromoDiscounts: confirm_order_discount(db, subtotal, voucher_code, previous_quote, product_lines)
        PromoDiscounts->>PromoDiscounts: quote_order_discount(db, subtotal, ...)
        PromoDiscounts->>PromoRepo: read_promotions_eligible_for_order(db, subtotal, now)
        PromoRepo->>DB: read_promotions_eligible_for_order() — SELECT khuyến mãi hóa đơn
        DB-->>PromoRepo: rows
        opt Có voucher_code
            PromoDiscounts->>PromoRepo: read_a_promotion_by_code(db, normalized_voucher)
            PromoRepo->>DB: read_a_promotion_by_code() — SELECT voucher
            DB-->>PromoRepo: row
        end
        PromoDiscounts->>PromoDiscounts: quote_requires_reconfirm(previous_quote, quote)
        PromoDiscounts-->>Service: quote + requires_reconfirm
        alt Voucher lỗi, báo giá trước không hợp lệ, subtotal đổi hoặc requires_reconfirm
            Service-->>Router: DiscountChangedError
        end
        Note over Service: Luồng QR không so quote_token
        Service->>Service: _allocate_net_amounts(lines, subtotal, discount_amount)
        Service->>OrderRepo: read_a_payment_key_by_name(db, "QR")
        OrderRepo->>DB: read_a_payment_key_by_name() — SELECT payment
        DB-->>OrderRepo: payment_key
        OrderRepo-->>Service: payment_key | LookupError
        loop Tối đa 8 lần
            Service->>Service: _new_order_code()
            Service->>OrderRepo: read_a_order_code_exists(db, order_code)
            OrderRepo->>DB: read_a_order_code_exists() — SELECT 1 FROM order
            DB-->>OrderRepo: row | None
            OrderRepo-->>Service: bool
        end
        Note over PromoDiscounts,DB: Cập nhật ngân sách theo campaign_key tăng dần trước khi cập nhật lượt dùng
        opt Đơn có giảm giá thuộc chiến dịch (campaign_spends)
            Service->>PromoDiscounts: consume_campaign_budgets(db, campaign_spends)
            PromoDiscounts->>CampRepo: update_a_campaign_used_amount_increment(db, campaign_key, amount)
            CampRepo->>DB: update_a_campaign_used_amount_increment() — UPDATE campaign_used_amount + amount <= budget RETURNING
            DB-->>CampRepo: row | None
            CampRepo-->>PromoDiscounts: CONSUMED | EXHAUSTED | None
            PromoDiscounts-->>Service: budget_consumed
            alt Hạn mức chiến dịch không còn đủ
                Service-->>Router: DiscountChangedError
            end
        end
        opt Có selected_promotion_key
            Service->>PromoDiscounts: consume_promotion(db, promotion_key)
            PromoDiscounts->>PromoRepo: update_a_promotion_used_amount_increment(db, promotion_key)
            PromoRepo->>DB: update_a_promotion_used_amount_increment() — UPDATE used_amount + 1 có điều kiện RETURNING
            DB-->>PromoRepo: row | None
            PromoRepo-->>PromoDiscounts: CONSUMED | EXHAUSTED | None
            PromoDiscounts-->>Service: consumed
            alt Không tăng được lượt
                Service-->>Router: DiscountChangedError
            end
        end
        loop Mỗi dòng
            Service->>CatStock: deduct_stock(db, variant_key, quantity)
            CatStock->>CatVariantsRepo: update_a_variant_deduct_stock(db, variant_key, quantity)
            CatVariantsRepo->>DB: update_a_variant_deduct_stock() — UPDATE variant_quantity - quantity RETURNING
            DB-->>CatVariantsRepo: row | None
            CatVariantsRepo-->>CatStock: None | ValueError
            CatStock-->>Service: None | ValueError → InsufficientStockError
        end
        Service->>OrderRepo: create_a_order(db, order_code, account_key, payment_key, shipping, ...)
        OrderRepo->>DB: create_a_order() — INSERT order RETURNING
        DB-->>OrderRepo: row
        OrderRepo-->>Service: order dict
        loop Mỗi dòng
            Service->>OrderRepo: create_a_order_detail(db, order_key, variant_key, quantity, ...)
            OrderRepo->>DB: create_a_order_detail() — INSERT order_detail
        end
        Service->>OrderRepo: create_a_order_status_history(db, order_key, to_value="PENDING", source="CUSTOMER")
        OrderRepo->>DB: create_a_order_status_history() — INSERT order_status_history
        Service->>ShopCarts: remove_ordered_variants(db, account_key, variant_keys)
        ShopCarts->>ShopCartRepo: read_a_cart_for_update(db, account_key)
        ShopCartRepo->>DB: read_a_cart_for_update() — SELECT cart FOR UPDATE
        ShopCarts->>ShopCartRepo: delete_cart_items(db, cart_key, variant_keys)
        ShopCartRepo->>DB: delete_cart_items() — DELETE cart_item
        Note over Service,DB: COMMIT khi thoát khối, lỗi bất kỳ thì ROLLBACK
    end
    opt Có biến thể về tồn 0 hoặc đã trừ ngân sách chiến dịch
        Service->>CatCache: invalidate(PRODUCTS)
        CatCache->>Redis: invalidate() — DEL catalog:products
    end
    opt Voucher vừa hết lượt hoặc chiến dịch vừa hết hạn mức
        Service->>CatCache: invalidate(HOME_VOUCHERS)
        CatCache->>Redis: invalidate() — DEL catalog:home_vouchers
    end
    Service-->>Router: order dict
    alt Thành công
        Router-->>Browser: 303 → /account/orders/{order_code} (chi tiết đơn, hiện VietQR)
    else MissingShippingInfoError, EmptyCartError, InsufficientStockError, DiscountChangedError, LookupError, RuntimeError
        Router->>Router: _checkout_page(session_factory, request, account_key, voucher, shipping, error)
        Router->>Service: build_checkout_quote(session_factory, account_key, voucher_code)
        Note over Service,DB: Chuỗi gọi đọc giỏ, catalog, promotion, identity như get-checkout.md
        Service-->>Router: quote dict
        Router-->>Browser: 400 (thiếu thông tin nhận hàng) hoặc 409 checkout/page.html kèm flash_error
    end
```
