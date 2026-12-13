# DELETE /api/v1/storefront/shopping/wishlist/items/{product_id}

UC-38 luồng 1a và 4b. Khách hàng có thể bỏ tim sản phẩm đã ngừng bán. Yêu cầu lặp lại cho cùng kết quả.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as shopping.routers.api_storefront_wishlists
    participant Service as shopping.services.wishlists
    participant Catalog as Catalog service
    participant Repo as shopping.repository.wishlists
    participant DB as PostgreSQL
    Browser->>Route: DELETE với cookie storefront và Origin
    break Origin không hợp lệ hoặc vai trò không được phép
        Route-->>Browser: 403
    end
    break Không có phiên hợp lệ
        Route-->>Browser: 401
    end
    Route->>Service: unlike_product(account_key, product_id)
    Note over Service,DB: Một transaction cho tra cứu và xóa
    Service->>Catalog: get_product_key(product_id, include_inactive=True)
    opt Sản phẩm tồn tại
        Service->>Repo: Tìm wishlist của tài khoản
        Repo->>DB: Đọc wishlist_key
        opt Có wishlist
            Service->>Repo: delete_a_wishlist_item(wishlist_key, product_key)
            Repo->>DB: DELETE dòng khớp, nếu có
        end
    end
    Service-->>Route: Commit
    Route-->>Browser: 200 liked=false
    Note over Browser,Route: Khi cập nhật thất bại, trình duyệt báo lỗi và giữ trạng thái trước đó.
```
