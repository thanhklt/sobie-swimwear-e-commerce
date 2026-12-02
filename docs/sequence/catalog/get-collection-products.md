# GET /api/v1/catalog/collections/{collection_key}/products

Trang hiển thị sản phẩm Đang bán thuộc bộ sưu tập trong khung danh sách dùng chung. Các tham số lọc, sắp xếp và phân trang gồm `gender_key`, `size_key`, `sort`, `page`, `min_price` và `max_price`. Phản hồi HTML có `Cache-Control: private, no-cache`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant DB as PostgreSQL
    Browser->>Route: GET /api/v1/catalog/collections/{collection_key}/products
    break Khóa bộ sưu tập sai định dạng UUID
        Route-->>Browser: HTML 404
    end
    break Tham số truy vấn không hợp lệ
        Route-->>Browser: HTML 400
    end
    Route->>Service: list_collection_products(collection_key, CollectionProductListQuery)
    Service->>Repo: list_taxonomy cho bốn loại phân loại
    Repo->>DB: SELECT danh mục, bộ sưu tập, giới tính và size
    DB-->>Repo: Phân loại
    Repo-->>Service: Danh sách lựa chọn
    break Bộ sưu tập không tồn tại
        Service-->>Route: CatalogError 404
        Route-->>Browser: HTML 404
    end
    Service->>Repo: search_products với khóa bộ sưu tập và bộ lọc hợp lệ
    Repo->>DB: SELECT sản phẩm ACTIVE thuộc bộ sưu tập, ảnh đầu tiên và min/max giá
    DB-->>Repo: Sản phẩm và giá biến thể ACTIVE
    Repo-->>Service: Sản phẩm đã sắp xếp
    Service->>Service: Lọc theo giá trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc, tên bộ sưu tập và miền thanh giá
    Route-->>Browser: HTML 200, collection_products.html
```

[Chi tiết sản phẩm](get-product-detail.md)
