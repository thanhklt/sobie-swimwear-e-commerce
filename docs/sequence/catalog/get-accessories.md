# GET /api/v1/catalog/accessories

Trang hiển thị sản phẩm Đang bán thuộc danh mục “Phụ kiện” trong khung danh sách dùng chung. Tham số `group` tùy chọn nhận slug từ `ACCESSORY_GROUPS`. Khi có nhóm, tiêu đề là tên nhóm và danh sách chỉ chứa sản phẩm có tên khớp ít nhất một mẫu của nhóm.

Các tham số lọc, sắp xếp và phân trang gồm `gender_key`, `size_key`, `collection_key`, `sort`, `page`, `min_price` và `max_price`. Phản hồi HTML có `Cache-Control: private, no-cache`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant DB as PostgreSQL
    Browser->>Route: GET /api/v1/catalog/accessories
    break Tham số truy vấn không hợp lệ
        Route-->>Browser: HTML 400
    end
    Route->>Service: list_accessories(AccessoryListQuery)
    Service->>Repo: list_taxonomy cho bốn loại phân loại
    Repo->>DB: SELECT danh mục, bộ sưu tập, giới tính và size
    DB-->>Repo: Phân loại
    Repo-->>Service: Danh sách lựa chọn
    break Không tìm thấy danh mục Phụ kiện
        Service-->>Route: CatalogError 404
        Route-->>Browser: HTML 404
    end
    Service->>Repo: search_products với khóa danh mục và bộ lọc hợp lệ
    Repo->>DB: SELECT sản phẩm ACTIVE trong danh mục, ảnh đầu tiên và min/max giá
    Note over Repo,DB: Nếu chọn nhóm, yêu cầu tên khớp ít nhất một mẫu ILIKE của nhóm
    DB-->>Repo: Sản phẩm và giá biến thể ACTIVE
    Repo-->>Service: Sản phẩm đã sắp xếp
    Service->>Service: Lọc theo giá trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc, nhóm phụ kiện và miền thanh giá
    Route-->>Browser: HTML 200, accessories.html
```

[Chi tiết sản phẩm](get-product-detail.md)
