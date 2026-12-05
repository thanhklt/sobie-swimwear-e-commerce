# Sequence — Wishlist sidebar / API wishlist

## GET `/api/v1/shopping/wishlist`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service
  participant Repo as shopping.repository
  participant Catalog as catalog.facade
  participant CatalogService as catalog.service
  participant CatalogRepo as catalog.repository
  participant Inventory as inventory.facade
  participant InventoryService as inventory.service
  participant InventoryRepo as inventory.repository
  participant Promotion as promotion.service
  participant DB

  opt Khách chưa đăng nhập hoặc phiên hết hạn
    Browser->>Browser: Dẫn tới đăng nhập với return_url gồm đường dẫn và query hiện tại
  end
  Browser->>Router: GET /api/v1/shopping/wishlist
  Router->>Service: get_wishlist_view
  Service->>Repo: list_wishlist_product_keys
  Service->>Catalog: get_wishlist_products(product_keys)
  Catalog->>CatalogService: get_wishlist_products
  CatalogService->>CatalogRepo: Đọc sản phẩm, ảnh và biến thể ACTIVE
  CatalogRepo->>DB: SELECT product, gallery và variant
  opt Có biến thể ACTIVE của sản phẩm ACTIVE
    CatalogService->>Inventory: get_stock(variant_keys)
    Inventory->>InventoryService: get_stock(variant_keys)
    InventoryService->>InventoryRepo: find_stock_quantities
    InventoryRepo->>DB: SELECT tồn kho theo biến thể
  end
  CatalogService-->>Catalog: Sản phẩm với availability và giá bán thấp nhất
  Catalog-->>Service: Tình trạng, min_price và has_price_range
  opt Có sản phẩm có giá
    Service->>Promotion: product_promotions_for_products
    Service->>Service: Tính sale_min_price
  end
  Note over Service: detail_url là null khi DISCONTINUED
  Service-->>Router: items + wishlist_count
  Router-->>Browser: JSON (mỗi item có availability và các trường giá)
  Browser->>Browser: Làm mờ ảnh và gắn nhãn khi hết hàng hoặc ngừng bán
```

## PUT / DELETE wishlist item

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.router
  participant Service as shopping.service

  Browser->>Router: PUT/DELETE /wishlist/items/{product_id}
  Router->>Service: like_product / unlike_product
  alt Thành công
    Service-->>Router: liked + wishlist_count
    Router-->>Browser: JSON, cập nhật biểu tượng và danh sách
  else Sản phẩm không còn được bán hoặc không tồn tại khi thêm
    Service-->>Router: WishlistProductNotFound
    Router-->>Browser: 404
    Browser->>Browser: Báo Không tìm thấy sản phẩm
  else Lỗi cập nhật hoặc kết nối
    Browser->>Browser: Hiện thông báo lỗi và giữ trạng thái nút tim
  end
```

Liên kết đăng nhập trong ngăn yêu thích và từ nút tim trên thẻ mang return_url bằng đường dẫn và query hiện tại. Identity kiểm tra đích qua danh sách cho phép của storefront.
