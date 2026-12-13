# C05 — GET /pages/about, /pages/policy, /pages/faq, /pages/size-guide

Nội dung được render bằng template Jinja. [Trang Bảng size](get-size-guide.md) đọc bảng số đo dùng chung với trang chi tiết, gồm tab Chân vịt và giày. Trang đầy đủ và mảnh HTML đều có `Cache-Control: private, no-cache` và `Vary: HX-Request`.

Chính sách và FAQ chỉ giới thiệu thanh toán QR khi `QR_PAYMENT_ENABLED` bật, ở cả trang đầy đủ và mảnh HTML. Footer của trang đầy đủ cũng dùng cờ này.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.facade → services
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant DB as PostgreSQL
    participant Router as catalog.routers.storefront_pages
    participant Route as catalog.routers.storefront_pages
    participant Service as catalog.services.info_pages
    participant Error as Handler 404
    participant Identity as identity.facade
    participant Template as Jinja
    Client->>Router: GET URL trang thông tin
    alt Khớp /pages/about, /pages/policy, /pages/faq hoặc /pages/size-guide
        Router->>Route: Gọi endpoint theo URL
        Route->>ShoppingFacade: load_header_counts(request)
    Note over Route: Dependency identity.facade nạp tên Khách hàng để render header storefront
        opt Phiên Khách hàng, Accept có text/html và không phải HTMX
            ShoppingFacade->>Shopping: get_header_counts(account_key)
            Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
            ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
            Shopping-->>ShoppingFacade: cart_count và wishlist_count
        end
        Route->>Service: get_info_page(slug)
        Service-->>Route: Tiêu đề và dữ liệu bảng size nếu cần
        alt HX-Request là true
            Route->>Template: Render catalog/storefront/pages/_fragment.html
            Template-->>Route: Mảnh HTML
            Route-->>Client: 200, mảnh HTML
            Client->>Client: Thay nội dung #main-content và cập nhật URL
            alt Liên kết Đổi trả ở footer
                Client->>Client: Giữ #doi-tra trong lịch sử và cuộn đến mục Đổi trả
            else Liên kết HTMX khác ở footer
                Client->>Client: Cuộn lên đầu trang
            end
        else Truy cập trực tiếp
            Route->>Template: Render catalog/storefront/pages/info_page.html
            Template-->>Route: Trang HTML đầy đủ
            Route-->>Client: 200, trang HTML đầy đủ
        end
    else URL bất kỳ không khớp route (kể cả /admin)
        Router->>Error: HTTPException 404
        alt HX-Request là true
            Error->>Template: Render _storefront/not_found_fragment.html
            Template-->>Error: Mảnh HTML
            Error-->>Client: 404, mảnh HTML
            Client->>Client: htmx:beforeSwap cho phép chèn mảnh vào #main-content
        else Accept có text/html
            opt URL thuộc portal
                Error->>Identity: Xác thực cookie storefront nếu có
                Identity-->>Error: Phiên cho giao diện storefront
            end
            Error->>ShoppingFacade: load_header_counts(request)
            opt Phiên Khách hàng
                ShoppingFacade->>Shopping: get_header_counts(account_key)
                Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
                ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
                Shopping-->>ShoppingFacade: cart_count và wishlist_count
            end
            Error->>Template: Render storefront_not_found.html
            Template-->>Error: Trang HTML đầy đủ
            Error-->>Client: 404, trang HTML đầy đủ
        else Request API
            Error-->>Client: 404, JSON Not Found
        end
    end
```
