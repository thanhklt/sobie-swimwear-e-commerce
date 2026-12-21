# DELETE /api/v1/storefront/shopping/wishlist/items/{product_id}

UC-38 luồng 1a và 4b. Khách hàng có thể bỏ tim sản phẩm đã ngừng bán. Yêu cầu lặp lại cho cùng kết quả.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.api_storefront_wishlists
    participant WS as shopping.services.wishlists
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant DB as PostgreSQL
    B->>R: wishlist_unlike() — DELETE /api/v1/storefront/shopping/wishlist/items/{product_id}
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>WS: unlike_product(session_factory, account_key, product_id)
    rect rgb(240, 245, 250)
        Note over WS,DB: transaction(db)
        WS->>CL: get_product_key(db, product_id, include_inactive=True)
        CL->>CPR: read_a_product_key(db, product_id, include_inactive=True)
        CPR->>DB: read_a_product_key() — SELECT product_key mọi trạng thái
        opt Có sản phẩm
            WS->>WR: read_a_wishlist_key(db, account_key)
            WR->>DB: read_a_wishlist_key() — SELECT wishlist_key
            opt Có wishlist
                WS->>WR: delete_a_wishlist_item(db, wishlist_key, product_key)
                WR->>DB: delete_a_wishlist_item() — DELETE wishlist_item
            end
        end
        WS->>WR: read_a_wishlist_item_count(db, account_key)
        WR->>DB: read_a_wishlist_item_count() — SELECT count(*)
        Note over WS,DB: Commit khi thành công, rollback khi lỗi
    end
    WS-->>R: liked=False, wishlist_count
    R-->>B: 200 JSON WishlistToggle
```
