# GET /account/profile

UC-04 · Xem hồ sơ của mình. Thêm `?edit=1` để mở chế độ Sửa.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_profile
    participant HC as shopping.services.header_counts
    participant CS as shopping.services.carts
    participant CaR as shopping.repository.carts
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: customer_profile() — GET /account/profile
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>HC: get_header_counts(session_factory, actor.account_key)
    Note over R,HC: Dependency shopping.facade.load_header_counts, chỉ chạy khi Accept text/html và không phải HX-Request
    HC->>CS: get_cart_count(db, account_key)
    CS->>CaR: read_cart_item_quantities(db, account_key)
    CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
    opt Giỏ có dòng
        CS->>CL: get_cart_variants(db, quantities)
        CL->>CV: read_variants_for_cart(db, variant_keys)
        CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
    end
    CS->>CS: _count_sellable_quantities(db, quantities, variants)
    opt Có biến thể còn bán
        CS->>CSt: get_stock(db, sellable)
        CSt->>CV: read_variants_stock(db, variant_keys)
        CV->>DB: read_variants_stock() — SELECT variant_quantity
    end
    HC->>WR: read_a_wishlist_item_count(db, account_key)
    WR->>DB: read_a_wishlist_item_count() — SELECT count(*) wishlist JOIN wishlist_item
    HC-->>R: cart_count, wishlist_count
    R->>SA: get_account_details(session_factory, actor.account_key, customers_only=True)
    Note over R,SA: Dependency identity.facade.load_account_summary, gắn request.state.account_summary
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    SA-->>R: account | None
    alt account là None
        R-->>B: 404 HTTPException
    else Có hồ sơ
        R->>R: _customer_profile_page(request, saved, account, values=account, editing=edit==1)
        R-->>B: 200 identity/storefront/account/profile.html
    end
```
