# GET /phu-kien

Mục Phụ kiện mở trang chi tiết của phụ kiện đang bán đầu tiên theo mã sản phẩm. Bộ chọn trên trang chi tiết cho phép chuyển giữa các phụ kiện đang bán.

Menu Phụ kiện gửi tham số `nhom` để mở một nhóm trên cùng endpoint. Catalog lấy sản phẩm Đang bán theo mẫu tên của nhóm, kèm ảnh đầu tiên và giá thấp nhất của các biến thể hợp lệ.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Catalog router
    participant Service as Catalog service
    participant Repo as Catalog repository
    participant DB as PostgreSQL
    Browser->>Route: GET /phu-kien hoặc GET /phu-kien?nhom=...
    alt Có nhóm hợp lệ
        Route->>Service: get_accessories_by_group(group)
        Service->>Repo: list_accessories_by_group(name_patterns)
        Repo->>DB: Lọc phụ kiện ACTIVE, đọc ảnh đại diện và giá
        Route-->>Browser: 200 HTML danh sách phụ kiện theo nhóm
    else Có tham số nhóm nhưng mã không hợp lệ
        Route-->>Browser: 404 HTML
    else Mở mục Phụ kiện chung
        Route->>Service: get_accessory_index()
        Service->>Repo: list_accessories()
        Repo->>DB: Đọc phụ kiện ACTIVE theo mã sản phẩm
        alt Có phụ kiện
            Route-->>Browser: 307 /products/{product_id}
        else Danh mục trống
            Route-->>Browser: 404 HTML
        end
    end
```

[Chi tiết sản phẩm](get-product-detail.md)
