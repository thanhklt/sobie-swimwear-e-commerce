# Sequence — Wishlist sidebar / API wishlist

## GET `/api/v1/storefront/shopping/wishlist`

```mermaid
sequenceDiagram
  participant Browser
  participant Router as shopping.routers.api_storefront_wishlists
  participant Service as shopping.services.wishlists
  participant Repo as shopping.repository.wishlists
  participant Catalog as catalog.facade
  participant CatalogLookups as catalog.services.lookups
  participant CatalogRepo as catalog.repository.variants
  participant Promotion as promotion.facade → service
  participant DB

  opt Khách chưa đăng nhập hoặc phiên hết hạn
    Browser->>Browser: Dẫn tới đăng nhập với return_url gồm đường dẫn và query hiện tại
  end
  Browser->>Router: GET /api/v1/storefront/shopping/wishlist
  Router->>Service: get_wishlist_view
  Service->>Repo: read_wishlist_item_product_keys
  Service->>Catalog: get_wishlist_products(product_keys)
  Catalog->>CatalogLookups: get_wishlist_products
  CatalogLookups->>CatalogRepo: Đọc sản phẩm, ảnh và các biến thể
  CatalogRepo->>DB: SELECT product, gallery và variant
  opt Có biến thể giá dương của sản phẩm ACTIVE
    CatalogLookups->>CatalogRepo: get_stock(db, variant_keys)
    CatalogRepo->>DB: SELECT variant_quantity FROM catalog.variant
  end
  CatalogLookups-->>Catalog: Sản phẩm với availability và giá bán thấp nhất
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
  participant Router as shopping.routers.api_storefront_wishlists
  participant Service as shopping.services.wishlists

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
