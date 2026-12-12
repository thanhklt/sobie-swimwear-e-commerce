# GET /api/v1/storefront/catalog/navigation

Menu Danh mục và Bộ sưu tập tải lựa chọn ở lần mở đầu tiên trên mỗi trang. API trả danh mục theo tên, gồm cả danh mục trống. Bộ sưu tập vẫn lọc theo sản phẩm Đang bán. Tất cả mở tìm kiếm không lọc, ảnh chân vịt mở tìm kiếm theo danh mục Chân vịt.

Trường `url` của nhóm `danh-muc` dẫn đến `/products?category=<tên>`. Với nhóm `bo-suu-tap`, URL dùng `collection=<tên>`. Tên được mã hóa trước khi đưa vào JSON.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as catalog.routers.api_storefront_navigation
    participant Service as catalog.services.browse
    participant Repo as catalog.repository.storefront
    participant DB as PostgreSQL
    participant Redis
    Browser->>Route: GET /api/v1/storefront/catalog/navigation
    Route->>Service: get_navigation_groups()
    Service->>Redis: GET catalog:taxa
    opt Thiếu key, payload hỏng hoặc GET lỗi
        Service->>Repo: Đọc phân loại, banner và nhóm có sản phẩm ACTIVE
        Repo->>DB: SELECT dữ liệu phân loại và nhóm
        Repo-->>Service: Dữ liệu vừa đọc
        Service->>Redis: SET catalog:taxa EX 3600
    end
    Note over Service,Redis: GET/SET lỗi ghi log cảnh báo. Dùng dữ liệu vừa đọc từ DB sau cache miss.
    Service-->>Route: CatalogGroup
    Route->>Route: Tạo URL tìm kiếm với tên đã mã hóa
    Route-->>Browser: 200 JSON gồm danh mục, bộ sưu tập và đường dẫn
    Browser->>Browser: Hiển thị nhóm trong menu đang mở
```

[Trang tìm kiếm](get-search.md)
