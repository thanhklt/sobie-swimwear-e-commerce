# POST /api/v1/shopping/cart/items

UC-18 kiểm tra trạng thái bán và tồn kho theo biến thể trước khi cập nhật giỏ. Khách vãng lai gửi số lượng đang có trong localStorage. Với Khách hàng, backend đọc và ghi giỏ cùng một transaction.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Middleware as SessionMiddleware
    participant Route as Shopping router
    participant Service as Shopping service
    participant Repo as Shopping repository
    participant Catalog as Catalog service
    participant Inventory as Inventory service
    Browser->>Middleware: POST JSON variant_key, quantity, guest_quantity
    Middleware->>Route: Kiểm tra Origin và xác thực phiên nếu có
    Route->>Service: add_cart_item(...)
    opt Có phiên Khách hàng
        Service->>Repo: Khóa giỏ và lấy số lượng hiện có
    end
    Service->>Catalog: get_cart_variants(variant_key)
    Service->>Inventory: Kiểm tra và khóa chia sẻ dòng tồn kho
    alt Biến thể không bán hoặc cộng dồn vượt tồn kho
        Service-->>Route: CartItemRejected
        Route-->>Browser: 409 message, available, in_cart
        opt Có giá trị available
            Browser->>Browser: Giới hạn bộ chọn theo max(0, available - in_cart)
        end
    else Có thể thêm vào giỏ
        opt Có phiên Khách hàng
            Service->>Repo: Lưu số lượng mới và commit
        end
        Route-->>Browser: 200 quantity, cart_count
        opt Khách vãng lai
            Browser->>Browser: Ghi số lượng vào sobie.guest-cart
        end
    end
```
