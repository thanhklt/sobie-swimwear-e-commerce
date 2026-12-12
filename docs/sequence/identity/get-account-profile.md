# GET /account/profile

UC-04 · Xem hồ sơ của mình. Thêm `?edit=1` để mở chế độ Sửa.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.facade → services
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant DB as PostgreSQL
    participant Route as identity.routers.storefront_profile
    participant Identity as identity.facade
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts
    Browser->>Route: GET /account/profile — Mở hồ sơ với phiên Khách hàng (tùy chọn edit=1)
    Route->>ShoppingFacade: load_header_counts(request)
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade->>Shopping: get_header_counts(account_key)
        Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
        ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
        Shopping-->>ShoppingFacade: cart_count và wishlist_count
    end
    Route->>Identity: load_account_summary(request, session_factory)
    Identity->>Service: get_account_details(session_factory, account_key, customers_only=True)
    Service->>Data: Đọc hồ sơ theo khóa tài khoản
    Service-->>Identity: Hồ sơ tài khoản
    Identity-->>Route: Hồ sơ và request.state.account_summary
    alt Query edit=1
        Route-->>Browser: 200 strict-origin, form Sửa với mã tài khoản và email chỉ xem (identity/storefront/account/profile.html)
    else Mặc định
        Route-->>Browser: 200 strict-origin, trang Xem và thông báo khi saved=1 (identity/storefront/account/profile.html)
    end
```
