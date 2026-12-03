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
  Service-->>Router: liked + wishlist_count
  Router-->>Browser: JSON (badge +1 / -1)
```
