# PUT /api/v1/storefront/shopping/wishlist/items/{product_id}

UC-38 Main 1–2, E1, E2. Trang chi tiết gửi yêu cầu sau khi Khách hàng bấm tim.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as shopping.routers.api_storefront_wishlists
    participant Service as shopping.services.wishlists
    participant Catalog as Catalog service
    participant Repo as shopping.repository.wishlists
    participant DB as PostgreSQL
    Browser->>Route: PUT với cookie storefront và Origin
    break Origin không hợp lệ hoặc vai trò không được phép
        Route-->>Browser: 403
    end
    break Không có phiên hợp lệ
        Route-->>Browser: 401
    end
    Route->>Service: like_product(account_key, product_id)
    Note over Service,DB: Một transaction cho kiểm tra sản phẩm và lưu wishlist
    Service->>Catalog: get_product_key(product_id)
    alt Sản phẩm không tồn tại hoặc INACTIVE
        Service-->>Route: WishlistProductNotFound
        Route-->>Browser: 404 Không tìm thấy sản phẩm
        Browser->>Browser: Hiện thông báo và giữ trạng thái nút tim
    else Sản phẩm ACTIVE
        Service->>Repo: Tìm wishlist của tài khoản
        Repo->>DB: Đọc wishlist_key
        Service->>Repo: create_a_wishlist_item(wishlist_key, product_key)
        Repo->>DB: INSERT với wishlist_item_added_at mặc định now()
        Note over Repo,DB: ON CONFLICT DO NOTHING giữ thời điểm thêm ban đầu.
        Service-->>Route: Commit
        Route-->>Browser: 200 liked=true
    end
```
