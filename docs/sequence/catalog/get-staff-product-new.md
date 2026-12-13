# C07 — GET /portal/catalog/products/new

Mở mẫu tạo sản phẩm. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    Client->>Session: GET /portal/catalog/products/new
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    Route->>Service: get_new_product_page()
    Service->>Repo: read_taxonomies
    Repo->>DB: SELECT giới tính và danh mục
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Giới tính và danh mục bắt buộc, khối size và giá tải sau khi chọn danh mục
    Route-->>Client: HTML 200, catalog/portal/products/form.html trong portal chung
```

## GET /portal/catalog/products/new/sizes

UC-14 bước 3. Form tạo gọi HTMX khi đổi `category_key` và thay toàn bộ khối size và giá. Lựa chọn size và giá đã nhập bị xóa khi đổi danh mục. Xóa lựa chọn danh mục đưa khối về trạng thái ban đầu.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.taxonomy
    participant VariantsRepo as catalog.repository.variants
    participant DB as PostgreSQL
    NV->>Route: GET /portal/catalog/products/new/sizes?category_key=UUID
    Route->>Route: Kiểm tra phiên Nhân viên và query
    Route->>Service: get_product_size_options(category_key)
    opt Đã chọn danh mục
        Service->>Repo: Đọc danh mục và loại size
        Repo->>DB: SELECT category theo khóa
        Service->>VariantsRepo: Đọc các size có tên thuộc SIZES_BY_TYPE
        VariantsRepo->>DB: SELECT size WHERE size_name IN tập size hợp lệ
    end
    Service-->>Route: Loại size và các lựa chọn theo thứ tự chuẩn
    Route-->>NV: HTML fragment với ô giá cho từng size, ô giá bắt buộc cho Free size hoặc lời nhắc chọn danh mục
```
