# Sequence — Wishlist sidebar / API wishlist

## GET `/api/v1/storefront/shopping/wishlist`

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.api_storefront_wishlists
    participant WS as shopping.services.wishlists
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant PD as promotion.services.discounts
    participant PR as promotion.repository.promotions
    participant DB as PostgreSQL
    B->>R: wishlist_get() — GET /api/v1/storefront/shopping/wishlist
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>WS: get_wishlist_view(session_factory, actor.account_key)
    WS->>WR: read_wishlist_item_product_keys(db, account_key)
    WR->>DB: read_wishlist_item_product_keys() — SELECT wishlist_item JOIN wishlist
    WS->>WS: _wishlist_items(db, product_keys)
    opt Không có sản phẩm
        WS->>WS: trả []
    end
    WS->>CL: get_wishlist_products(db, product_keys)
    CL->>CPR: read_products_by_keys(db, product_keys)
    CPR->>DB: read_products_by_keys() — SELECT product kèm ảnh đầu
    CL->>CV: read_variants_for_wishlist(db, products)
    CV->>DB: read_variants_for_wishlist() — SELECT variant giá bán
    opt Có biến thể còn bán
        CL->>CSt: get_stock(db, variant_keys)
        CSt->>CV: read_variants_stock(db, variant_keys)
        CV->>DB: read_variants_stock() — SELECT variant_quantity
    end
    CL-->>WS: WishlistProduct theo product_key
    opt Có sản phẩm có giá
        WS->>PD: product_promotions_for_products(db, priced_keys)
        PD->>PR: read_promotions_for_products(db, product_keys)
        PR->>DB: read_promotions_for_products() — SELECT product_promotion đang hiệu lực
    end
    WS-->>R: items, wishlist_count
    R-->>B: 200 JSON WishlistView, no-store
```
