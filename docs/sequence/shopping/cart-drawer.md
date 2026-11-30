# Sequence — Giỏ hàng sidebar / API cart

## GET `/api/v1/shopping/cart`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Catalog as catalog.facade
  participant Promotion as promotion.service
  participant DB

  Browser->>Router: GET /api/v1/shopping/cart
  Router->>Service: get_cart_view
  Service->>Repo: cart_quantities
  Service->>Catalog: get_cart_variants
  Catalog->>DB: SELECT variant/product/size
  Service->>Promotion: product_promotions_for_products(product_keys)
  Promotion->>DB: Đọc khuyến mãi theo sản phẩm đang ENABLED trong một truy vấn
  Promotion-->>Service: Khuyến mãi theo product_key
  Service->>Service: Tính đơn giá sau giảm và thành tiền từng dòng
  Service-->>Router: items + subtotal và cart_count chỉ tính dòng còn bán
  Router-->>Browser: JSON
  Browser->>Browser: Hiện giá gốc gạch ngang và nhãn Ngừng bán nếu có
```

## POST set-qty / remove

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Catalog as catalog.facade
  participant Inventory as inventory.service

  Browser->>Router: POST /cart/set-qty hoặc /cart/remove
  Router->>Service: set_cart_item_quantity
  Service->>Repo: lock_cart
  Service->>Catalog: get_cart_variants
  opt Sửa số lượng > 0 của dòng còn bán
    Service->>Inventory: get_stock_for_cart_merge
  end
  alt Cập nhật hợp lệ
    Service->>Repo: set_cart_quantity
    Service-->>Router: cart_count chỉ tính dòng còn bán
    Router-->>Browser: JSON
    Browser->>Router: GET /api/v1/shopping/cart
  else Không thể cập nhật số lượng
    Service-->>Router: CartItemRejected
    Router-->>Browser: 409 + message
    Browser->>Router: GET /api/v1/shopping/cart
    Browser->>Browser: Hiện lại số lượng hiện tại và thông báo lỗi
  end
```
