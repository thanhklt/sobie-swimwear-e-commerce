# GET /api/v1/storefront/catalog/navigation

Menu Danh mục và Bộ sưu tập tải lựa chọn ở lần mở đầu tiên trên mỗi trang. API trả danh mục theo tên, gồm cả danh mục trống. Bộ sưu tập vẫn lọc theo sản phẩm Đang bán. Tất cả mở tìm kiếm không lọc, ảnh chân vịt mở tìm kiếm theo danh mục Chân vịt.

Trường `url` của nhóm `danh-muc` dẫn đến `/products?category=<tên>`. Với nhóm `bo-suu-tap`, URL dùng `collection=<tên>`. Tên được mã hóa trước khi đưa vào JSON.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Router as catalog.routers.api_storefront_navigation
    participant Browse as catalog.services.browse
    participant Common as catalog.services._common
    participant Cache as catalog.cache
    participant TaxRepo as catalog.repository.taxonomy
    participant StoreRepo as catalog.repository.storefront
    participant Redis
    participant DB as PostgreSQL

    Browser->>Router: storefront_navigation() — GET /api/v1/storefront/catalog/navigation
    Router->>Browse: get_navigation_groups(session_factory)
    Note over Browse,DB: async with session_factory() as db, chỉ đọc, không transaction
    Browse->>Common: _storefront_taxa(db)
    Common->>Cache: read(TAXA, TAXONOMIES)
    Cache->>Redis: read() — GET catalog:taxa
    Redis-->>Cache: payload | None
    Cache-->>Common: cache.Taxa | None (lỗi Redis trả None)
    opt Cache miss
        Common->>TaxRepo: read_taxonomies(db, "categories")
        TaxRepo->>DB: read_taxonomies() — SELECT category
        DB-->>TaxRepo: rows
        Common->>TaxRepo: read_collections_for_staff(db)
        TaxRepo->>DB: read_collections_for_staff() — SELECT collection
        DB-->>TaxRepo: rows
        Common->>TaxRepo: read_taxonomies(db, "genders")
        TaxRepo->>DB: read_taxonomies() — SELECT gender
        DB-->>TaxRepo: rows
        Common->>TaxRepo: read_taxonomies(db, "sizes")
        TaxRepo->>DB: read_taxonomies() — SELECT size
        DB-->>TaxRepo: rows
        TaxRepo-->>Common: list[dict] mỗi loại
        Common->>StoreRepo: read_taxonomies_for_navigation(db)
        StoreRepo->>DB: read_taxonomies_for_navigation() — UNION ALL category + collection có SP ACTIVE
        DB-->>StoreRepo: rows
        StoreRepo-->>Common: rows
        Common->>Cache: write(TAXA, TAXONOMIES, taxa)
        Cache->>Redis: write() — SET catalog:taxa EX 3600
    end
    Common-->>Browse: cache.Taxa
    Browse-->>Router: taxa.navigation (tuple CatalogGroup)
    Router->>Router: url_for("storefront_search") + NavigationResponse.model_validate(menus)
    Router-->>Browser: 200 JSON NavigationResponse, Cache-Control no-store
    Note over Router,Browser: Lỗi DB không được bắt ở service hay router → 500 mặc định
```

[Trang tìm kiếm](../storefront_products/get-products.md)
