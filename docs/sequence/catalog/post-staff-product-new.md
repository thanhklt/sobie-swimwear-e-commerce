# C08 — POST /api/v1/catalog/staff/products/new

Tạo sản phẩm INACTIVE và một biến thể ACTIVE cho mỗi size trong cùng transaction. Giá bán để NULL, tồn kho và giá vốn mặc định 0. Form nhận `name`, `description`, `gender_key`, các `size_key` bắt buộc và URL ảnh tùy chọn. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /api/v1/catalog/staff/products/new
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: HTTP 403
    end
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: HTML 401 có liên kết đăng nhập portal
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    Route->>Route: Kiểm tra khóa trên path và đọc form
    Route->>Route: ProductCreate.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: create_product(body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa tên, kiểm tra trùng và cấp mã sản phẩm
    Repo->>DB: pg_advisory_xact_lock và SELECT
    Service->>Repo: insert_product rồi đọc size và kiểm tra SKU
    Repo->>DB: INSERT sản phẩm, SELECT size cố định và SKU
    Service->>Repo: insert_variants và replace_gallery nếu có ảnh
    Repo->>DB: INSERT một variant cho mỗi size, SKU mã SP-size, và gallery
    DB-->>Repo: Kết quả hoặc lỗi ràng buộc
    Repo-->>Service: product_key, lỗi trùng trả 409
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa sản phẩm?product_created=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
