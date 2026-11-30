# GET /api/v1/catalog/navigation

Menu Sản phẩm và Bộ sưu tập tải lựa chọn trong lần mở đầu tiên trên mỗi trang. Catalog chỉ đưa vào menu những danh mục và bộ sưu tập có sản phẩm Đang bán.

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

[Trang danh sách theo nhóm](get-product-group.md)
