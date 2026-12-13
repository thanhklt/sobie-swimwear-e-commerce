# PUT /api/v1/storefront/shopping/wishlist/items/{product_id}

UC-38 Main 1–2, E1, E2. Trang chi tiết gửi yêu cầu sau khi Khách hàng bấm tim.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.api_storefront_wishlists
    participant WS as shopping.services.wishlists
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant DB as PostgreSQL
    B->>R: wishlist_like() — PUT /api/v1/storefront/shopping/wishlist/items/{product_id}
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>WS: like_product(session_factory, account_key, product_id)
    rect rgb(240, 245, 250)
        Note over WS,DB: transaction(db)
        WS->>CL: get_product_key(db, product_id)
        CL->>CPR: read_a_product_key(db, product_id, include_inactive=False)
        CPR->>DB: read_a_product_key() — SELECT product_key WHERE ACTIVE
        opt Không có sản phẩm đang bán
            WS-->>R: raise WishlistProductNotFound
        end
        WS->>WR: read_a_wishlist_key(db, account_key)
        WR->>DB: read_a_wishlist_key() — SELECT wishlist_key
        opt Chưa khởi tạo wishlist
            WS-->>R: raise RuntimeError (500)
        end
        WS->>WR: create_a_wishlist_item(db, wishlist_key, product_key)
        WR->>DB: create_a_wishlist_item() — INSERT wishlist_item ON CONFLICT DO NOTHING
        WS->>WR: read_a_wishlist_item_count(db, account_key)
        WR->>DB: read_a_wishlist_item_count() — SELECT count(*)
        Note over WS,DB: Commit khi thành công, rollback khi lỗi
    end
    alt WishlistProductNotFound
        R-->>B: 404 JSON ErrorMessage Không tìm thấy sản phẩm
    else Thành công
        WS-->>R: liked=True, wishlist_count
        R-->>B: 200 JSON WishlistToggle
    end
```
