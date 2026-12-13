# Sequence — Giỏ hàng sidebar / API cart

## GET `/api/v1/storefront/shopping/cart`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.routers.api_storefront_carts
  participant Service as shopping.services.carts
  participant Repo as shopping.repository.carts
  participant Catalog as catalog.facade
  participant Promotion as promotion.facade → service
  participant DB

  Browser->>Router: GET /api/v1/storefront/shopping/cart
  Router->>Service: get_cart_view
  Service->>Repo: read_cart_item_quantities
  Service->>Catalog: get_cart_variants
  Catalog->>DB: SELECT variant/product/size
  Service->>Promotion: product_promotions_for_products(product_keys)
  Promotion->>DB: Đọc khuyến mãi theo sản phẩm đang ENABLED trong một truy vấn
  Promotion-->>Service: Khuyến mãi theo product_key
  Service->>Catalog: get_stock(db, variant_keys)
  Catalog->>DB: SELECT variant_quantity FROM catalog.variant
  Service->>Service: Tính đơn giá sau giảm và thành tiền từng dòng
  Service-->>Router: items có tồn hiện hành, số đếm và các khoản tạm tính trên dòng còn bán và còn hàng
  Router-->>Browser: JSON
  Browser->>Browser: Hiện giá, cảnh báo Ngừng bán / Hết hàng / Chỉ còn N; chỉ cho xóa dòng ngừng bán
```

## POST `/api/v1/storefront/shopping/cart/guest-view`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.routers.api_storefront_carts
  participant Service as shopping.services.carts
  participant Catalog as catalog.facade
  participant Promotion as promotion.facade → service

  Browser->>Browser: Đọc localStorage, lọc UUID và số lượng sai, gộp khóa trùng, giữ tối đa 100 dòng
  Browser->>Router: POST /api/v1/storefront/shopping/cart/guest-view (JSON items)
  alt Origin thiếu hoặc không hợp lệ
    Router-->>Browser: 403 từ middleware
  else Body không hợp lệ hoặc quá 100 dòng
    Router-->>Browser: 422
  else Body hợp lệ, mọi loại phiên
    Router->>Service: get_guest_cart_view
    Service->>Service: Cộng dồn khóa trùng, chặn mỗi tổng ở 2147483647
    opt Có dòng cần đọc
      Service->>Catalog: get_cart_variants
      Service->>Promotion: Đọc khuyến mãi sản phẩm hiện hành
      Service->>Catalog: get_stock(db, variant_keys)
    end
    Service-->>Router: Dòng tồn tại trong catalog, tạm tính và cart_count
    Router-->>Browser: 200 JSON, Cache-Control no-store
    Browser->>Browser: Xóa khóa lạ đã gửi, hiển thị trạng thái từng dòng và cập nhật biểu tượng từ cart_count của server
    opt Có mã voucher đã lưu
      Browser->>Browser: Xem trước mức giảm với giỏ local và voucher
    end
  end
```

## Sửa số lượng và xóa dòng trong giỏ vãng lai

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.routers.api_storefront_carts
  participant Service as shopping.services.carts
  participant Catalog as catalog.facade

  alt Bấm tăng
    Browser->>Router: POST /api/v1/storefront/shopping/cart/items (variant_key, quantity=1, guest_quantity)
    Router->>Service: add_cart_item với account_key=None
    Service->>Service: Kiểm trạng thái bán qua catalog.facade
    Service->>Catalog: lock_stock(db, variant_keys, mode="share")
    alt Tăng được
      Router-->>Browser: 200 và số lượng mới
      Browser->>Browser: Ghi số lượng nếu localStorage vẫn khớp lúc gửi
    else Không tăng được
      Router-->>Browser: 409 và message
      Browser->>Browser: Giữ số lượng và hiện lỗi sau khi tải lại giỏ
    end
  else Bấm giảm hoặc xóa
    Browser->>Browser: Giảm 1 và xóa nếu về 0, hoặc xóa dòng được chọn
  end
  Browser->>Router: POST /api/v1/storefront/shopping/cart/guest-view nếu giỏ còn dòng
```

## POST set-qty / remove

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.routers.api_storefront_carts
  participant Service as shopping.services.carts
  participant Repo as shopping.repository.carts
  participant Catalog as catalog.facade

  Browser->>Router: POST /cart/set-qty hoặc /cart/remove
  Router->>Service: set_cart_item_quantity
  Service->>Repo: read_a_cart_for_update
  Service->>Catalog: get_cart_variants
  opt Tăng số lượng của dòng còn bán
    Service->>Catalog: lock_stock(db, variant_keys, mode="share")
  end
  alt Cập nhật hợp lệ
    Service->>Repo: update_a_cart_item_quantity
    Service->>Catalog: get_stock(db, variant_keys)
    Service-->>Router: cart_count chỉ tính số lượng dòng còn bán và có tồn dương
    Router-->>Browser: JSON
    Browser->>Router: GET /api/v1/storefront/shopping/cart
  else Không thể cập nhật số lượng
    Service-->>Router: CartItemRejected
    Router-->>Browser: 409 + message
    Browser->>Router: GET /api/v1/storefront/shopping/cart
    Browser->>Browser: Hiện lại số lượng hiện tại và thông báo lỗi
  end
```

Ngăn giỏ khách hàng và vãng lai hiển thị tồn hiện hành từ phản hồi. Dòng vượt tồn hiện “Chỉ còn N”. Dòng ngừng bán chỉ có nút Xóa. Liên kết Thanh toán vẫn mở checkout hoặc chuyển khách vãng lai qua đăng nhập.

Phản hồi xem giỏ giữ subtotal sau giảm và thêm original_subtotal, product_discount để hiển thị tạm tính trước giảm và số tiền giảm theo sản phẩm. Kết quả guest-view cấp số đếm cho biểu tượng giỏ vãng lai sau khi tải ngăn giỏ. Khi phiên Khách hàng hết hạn, ngăn giỏ chuyển sang đăng nhập kèm đường dẫn và query hiện tại.
