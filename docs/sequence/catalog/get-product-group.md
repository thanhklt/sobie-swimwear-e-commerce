# GET /san-pham/{kind}/{group_key}

`kind` nhận `danh-muc` hoặc `bo-suu-tap`. Trang hiển thị sản phẩm Đang bán thuộc nhóm, ảnh đầu tiên và giá thấp nhất trong các biến thể đang bán.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant DB as PostgreSQL
    participant Render as Jinja
    Browser->>Route: GET /san-pham/{kind}/{group_key}
    break kind không hợp lệ hoặc group_key sai định dạng UUID
        Route-->>Browser: 404 HTML
    end
    Route->>Service: get_catalog_group(kind, group_key đã giải mã)
    Service->>Repo: find_group_name(kind, group_key)
    Repo->>DB: Đọc tên nhóm theo khóa
    alt Nhóm tồn tại
        Service->>Repo: list_group_products(kind, group_key)
        Repo->>DB: Đọc sản phẩm ACTIVE, ảnh và giá
        Service-->>Route: Tên nhóm và danh sách sản phẩm
        Route->>Render: catalog/product_group.html
        Route-->>Browser: 200 HTML
    else Nhóm không tồn tại
        Route-->>Browser: 404 HTML
    end
```

[Chi tiết sản phẩm](get-product-detail.md)
