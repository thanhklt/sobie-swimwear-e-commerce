# C05 — GET /pages/policy

Nội dung được render bằng template Jinja. [Trang Bảng size](get-pages-size-guide.md) đọc bảng số đo dùng chung với trang chi tiết, gồm tab Chân vịt và giày. Trang đầy đủ và mảnh HTML đều có `Cache-Control: private, no-cache` và `Vary: HX-Request`.

Chính sách và FAQ chỉ giới thiệu thanh toán QR khi `QR_PAYMENT_ENABLED` bật, ở cả trang đầy đủ và mảnh HTML. Footer của trang đầy đủ cũng dùng cờ này.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Router as catalog.routers.storefront_pages
    participant InfoPages as catalog.services.info_pages
    participant ShopHeader as shopping.services.header_counts
    participant ShopCarts as shopping.services.carts
    participant ShopCartsRepo as shopping.repository.carts
    participant ShopWishRepo as shopping.repository.wishlists
    participant IdAccounts as identity.services.accounts
    participant IdAccountsRepo as identity.repository.accounts
    participant CatLookups as catalog.services.lookups
    participant CatStock as catalog.services.stock
    participant VarRepo as catalog.repository.variants
    participant DB as PostgreSQL

    Browser->>Router: storefront_policy() — GET /pages/policy
    Note over Router: SessionMiddleware đã gắn request.state.auth_session
    opt Khách hàng, Accept text/html, không HX-Request (dependency load_header_counts)
        Router->>ShopHeader: get_header_counts(session_factory, account_key)
        ShopHeader->>ShopCarts: get_cart_count(db, account_key)
        ShopCarts->>ShopCartsRepo: read_cart_item_quantities(db, account_key)
        ShopCartsRepo->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        DB-->>ShopCartsRepo: rows
        ShopCartsRepo-->>ShopCarts: dict[variant_key, quantity]
        opt Giỏ có dòng
            ShopCarts->>CatLookups: get_cart_variants(db, variant_keys)
            CatLookups->>VarRepo: read_variants_for_cart(db, variant_keys)
            VarRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
            DB-->>VarRepo: rows
            VarRepo-->>CatLookups: dict[variant_key, biến thể]
            CatLookups-->>ShopCarts: variants
        end
        ShopCarts->>ShopCarts: _count_sellable_quantities(db, quantities, variants)
        opt Có biến thể còn bán
            ShopCarts->>CatStock: get_stock(db, sellable)
            CatStock->>VarRepo: read_variants_stock(db, variant_keys)
            VarRepo->>DB: read_variants_stock() — SELECT variant_quantity
            DB-->>VarRepo: rows
            VarRepo-->>CatStock: dict[variant_key, int]
            CatStock-->>ShopCarts: stock
        end
        ShopCarts-->>ShopHeader: cart_count
        ShopHeader->>ShopWishRepo: read_a_wishlist_item_count(db, account_key)
        ShopWishRepo->>DB: read_a_wishlist_item_count() — SELECT count wishlist_item
        DB-->>ShopWishRepo: int
        ShopWishRepo-->>ShopHeader: wishlist_count
        ShopHeader-->>Router: request.state.header_counts
    end
    opt Khách hàng (dependency load_account_summary)
        Router->>IdAccounts: get_account_details(session_factory, account_key, customers_only=True)
        IdAccounts->>IdAccountsRepo: read_a_account_record(db, key)
        IdAccountsRepo->>DB: read_a_account_record() — SELECT account JOIN role
        DB-->>IdAccountsRepo: row | None
        IdAccountsRepo-->>IdAccounts: record
        IdAccounts-->>Router: account | None → request.state.account_summary
    end
    Router->>Router: _render_info_page(request, "policy")
    Router->>InfoPages: get_info_page("policy")
    InfoPages-->>Router: dict(title)
    alt HX-Request true
        Router-->>Browser: 200 catalog/storefront/pages/_fragment.html, Cache-Control private no-cache, Vary HX-Request
    else Trang đầy đủ
        Router-->>Browser: 200 catalog/storefront/pages/page.html, Cache-Control private no-cache, Vary HX-Request
    end
```
