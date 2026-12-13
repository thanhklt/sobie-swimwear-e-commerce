# POST /api/v1/storefront/shopping/cart/items

UC-18 kiểm tra trạng thái bán của sản phẩm cha, giá và tồn kho của size trước khi cập nhật giỏ. Khung thêm nhanh trên thẻ gửi số lượng 1 theo UC-18 1a. Khách vãng lai gửi số lượng đang có trong localStorage. Với Khách hàng, backend đọc và ghi giỏ cùng một transaction.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Middleware as SessionMiddleware
    participant Route as shopping.routers.api_storefront_carts
    participant Service as shopping.services.carts
    participant Repo as shopping.repository.carts
    participant Catalog as catalog.facade
    opt Khách vãng lai
        Browser->>Browser: Lọc giỏ local và từ chối thêm biến thể mới nếu đã đủ 100 dòng
    end
    Browser->>Middleware: POST JSON variant_key, quantity, guest_quantity
    Middleware->>Route: Kiểm tra Origin và xác thực phiên nếu có
    Route->>Service: add_cart_item(...)
    opt Có phiên Khách hàng
        Service->>Repo: Khóa giỏ và lấy số lượng hiện có
    end
    Service->>Catalog: get_cart_variants(variant_key)
    Service->>Catalog: lock_stock(db, variant_keys, mode="share")
    alt Sản phẩm đã ngừng bán, size chưa có giá hợp lệ hoặc cộng dồn vượt tồn kho
        Service-->>Route: CartItemRejected
        Route-->>Browser: 409 message, available, in_cart
        alt Gọi từ khung thêm nhanh
            Browser->>Browser: Hiện message, khóa nút nếu available bằng 0
        else Gọi từ trang chi tiết và có available
            Browser->>Browser: Giới hạn bộ chọn theo max(0, available - in_cart)
        end
    else Có thể thêm vào giỏ
        opt Có phiên Khách hàng
            Service->>Repo: Lưu số lượng mới
            Service->>Catalog: get_stock(db, variant_keys) để đếm dòng còn hàng
            Service->>Service: Commit
        end
        Route-->>Browser: 200 quantity, cart_count
        opt Khách vãng lai thực sự
            Browser->>Browser: Ghi số lượng vào sobie.guest-cart
        end
        alt Phiên Khách hàng hết hạn (cart_count null)
            Browser->>Browser: Báo phiên hết hạn và yêu cầu tải lại trang
        else Thêm thành công
            Browser->>Browser: Cập nhật số trên biểu tượng giỏ và phát sobie:open-cart
            opt Gọi từ khung thêm nhanh
                Browser->>Browser: Hiện "Đã thêm size …" hoặc "Đã thêm vào giỏ hàng"
            end
        end
    end
```
