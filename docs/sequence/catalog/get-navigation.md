# GET /api/v1/catalog/navigation

Menu Sản phẩm và Bộ sưu tập tải lựa chọn trong lần mở đầu tiên trên mỗi trang. Catalog chỉ đưa vào menu những danh mục và bộ sưu tập có sản phẩm Đang bán.

Trường `url` của nhóm `danh-muc` dẫn đến `/api/v1/catalog/categories/{category_key}/products`. Trường `url` của nhóm `bo-suu-tap` dẫn đến `/api/v1/catalog/collections/{collection_key}/products`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant DB as PostgreSQL
    Browser->>Route: GET /api/v1/catalog/navigation
    Route->>Service: get_navigation_groups()
    Service->>Repo: list_navigation_groups()
    Repo->>DB: Đọc nhóm có sản phẩm ACTIVE
    DB-->>Repo: Mã, tên và loại nhóm
    Service-->>Route: CatalogGroup
    Route-->>Browser: 200 JSON gồm danh mục, bộ sưu tập và đường dẫn
    Browser->>Browser: Hiển thị nhóm trong menu đang mở
```

[Trang danh mục](get-category-products.md) · [Trang bộ sưu tập](get-collection-products.md)
