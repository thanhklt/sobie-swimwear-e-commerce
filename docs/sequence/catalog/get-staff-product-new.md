# C07 — GET /api/v1/catalog/staff/products/new

Mở mẫu tạo sản phẩm. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: GET /api/v1/catalog/staff/products/new
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    Route->>Service: get_new_product_page()
    Service->>Repo: list_taxonomy
    Repo->>DB: SELECT giới tính và danh mục
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Giới tính và danh mục bắt buộc, khối size và giá tải sau khi chọn danh mục
    Route-->>Client: HTML 200, staff/edit.html trong portal chung
```

## GET /api/v1/catalog/staff/products/new/sizes

UC-14 bước 3. Form tạo gọi HTMX khi đổi `category_key` và thay toàn bộ khối size và giá. Lựa chọn size và giá đã nhập bị xóa khi đổi danh mục. Xóa lựa chọn danh mục đưa khối về trạng thái ban đầu.

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    NV->>Route: GET /api/v1/catalog/staff/products/new/sizes?category_key=UUID
    Route->>Route: Kiểm tra phiên Nhân viên và query
    Route->>Service: get_product_size_options(category_key)
    opt Đã chọn danh mục
        Service->>Repo: Đọc danh mục và loại size
        Repo->>DB: SELECT category theo khóa
        Service->>Repo: Đọc các size có tên thuộc SIZES_BY_TYPE
        Repo->>DB: SELECT size WHERE size_name IN tập size hợp lệ
    end
    Service-->>Route: Loại size và các lựa chọn theo thứ tự chuẩn
    Route-->>NV: HTML fragment với ô giá cho từng size, ô giá bắt buộc cho Free size hoặc lời nhắc chọn danh mục
```
